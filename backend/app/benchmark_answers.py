"""Compare retrieval with and without Gemini on the same public NBC questions."""

import argparse
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter
from unittest.mock import patch

import httpx

from .benchmark import DATASETS, K, distribution, instrument, local_api, measured_search, quality
from .core.config import BACKEND
from .evaluate import Case


def claims_for_review(data, relevant):
    by_rank = {hit.rank: hit for hit in data.results}
    claims = []
    for claim in data.answer or []:
        hit = by_rank[claim.source_rank]
        claims.append({
            **claim.model_dump(),
            "chunk_id": hit.chunk_id,
            "url": hit.source_url,
            "labeled_hit": str(hit.chunk_id) in relevant,
            "quote_matches": (
                data.context is not None and hit.rank in data.context.source_ranks
                and " ".join(claim.quote.split()) in " ".join(hit.chunk_text.split())
            ),
        })
    return claims


def ratio(count, total):
    return count / total if total else None


def answer_scores(records):
    positive = [r for r in records if r["relevant"]]
    negative = [r for r in records if not r["relevant"]]
    answers = [r for r in records if r["claims"]]
    claims = [c for r in answers for c in r["claims"]]
    return {
        "answered": len(answers),
        "unavailable": sum(r["status"] == "unavailable" for r in records),
        "answerable_coverage": ratio(sum(bool(r["claims"]) for r in positive), len(positive)),
        "answerable_with_labeled_citation": ratio(
            sum(any(c["labeled_hit"] for c in r["claims"]) for r in positive), len(positive)
        ),
        "correct_abstention": ratio(
            sum(r["status"] in ("no_results", "insufficient_evidence") for r in negative),
            len(negative),
        ),
        "unsupported_questions_answered": sum(bool(r["claims"]) for r in negative),
        "claims": len(claims),
        "quote_match_rate": ratio(sum(c["quote_matches"] for c in claims), len(claims)),
        "labeled_citation_rate": ratio(sum(c["labeled_hit"] for c in claims), len(claims)),
        "link_coverage": ratio(sum(bool(c["url"]) for c in claims), len(claims)),
    }


def reviewed_scores(report, review):
    """Score a separate review of this exact run. Never transfer verdicts to new output."""
    if review["utc"] != report["utc"]:
        raise ValueError("Review belongs to a different run.")
    rows = report["after"]["rows"]
    answered = {row["case"]: row for row in rows if row["claims"]}
    judgments = review["judgments"]
    if set(judgments) != set(answered):
        raise ValueError("Review every generated answer exactly once.")
    support, relevant, correct = [], [], 0
    for key, item in judgments.items():
        flags = item["supported"]
        if len(flags) != len(answered[key]["claims"]) or not all(
            isinstance(x, bool) for x in [*flags, item["on_topic"], item["core_correct"]]
        ):
            raise ValueError(f"Expected boolean judgments for each claim and answer in {key}.")
        support.extend(flags)
        relevant.append(item["on_topic"])
        correct += bool(answered[key]["relevant"]) and item["core_correct"]
    return {
        "faithfulness": mean(support) if support else None,
        "unsupported_claim_rate": ratio(support.count(False), len(support)),
        "answer_relevance": mean(relevant) if relevant else None,
        "core_correctness": ratio(correct, sum(bool(row["relevant"]) for row in rows)),
    }


def run(split):
    from .benchmark_resources import monitor, storage
    from .main import app
    from .services import hybrid
    from .services.gemini import SYSTEM_PROMPT

    service = app.state.retrieval
    settings = service.settings
    if settings.search_mode != "hybrid" or service.hybrid is not hybrid.search:
        raise RuntimeError("This comparison requires the configured hybrid adapter.")
    if not settings.gemini_api_key or not settings.gemini_api_key.get_secret_value().strip():
        raise RuntimeError("Configure Gemini before running the comparison.")
    path = BACKEND / "evaluation" / DATASETS[split]
    cases = {f"{split}-{i:02}": Case.model_validate(row)
             for i, row in enumerate(json.loads(path.read_text(encoding="utf-8")), 1)}
    keys = list(cases)
    random.Random(1).shuffle(keys)
    report = {
        "utc": datetime.now(timezone.utc).isoformat(), "split": split, "k": K,
        "embedding_model": hybrid.EMBED_MODEL_NAME, "model": settings.gemini_model,
        "system_prompt": SYSTEM_PROMPT,
    }
    # Observe only Gemini HTTP calls in this isolated, single-client process.
    post = httpx.post
    usage = {}

    def track(*args, **kwargs):
        start = perf_counter()
        usage["attempts"] = usage.get("attempts", 0) + 1
        usage.pop("http_status", None)
        try:
            response = post(*args, **kwargs)
        finally:
            usage["provider_ms"] = usage.get("provider_ms", 0) + (perf_counter() - start) * 1000
        usage["http_status"] = response.status_code
        if response.is_success:
            payload = response.json()
            fields = ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount", "totalTokenCount")
            counts = usage.setdefault("tokens", {})
            for k, v in payload.get("usageMetadata", {}).items():
                if k in fields:
                    counts[k] = counts.get(k, 0) + v
        return response

    with local_api(app) as (client, startup), instrument(service) as capture:
        report["startup_s"] = startup
        report["device"] = str(hybrid._get_embedder().device)
        measured_search(client, "What is the liquidity coverage ratio?", capture)
        for stage in ("before", "after"):
            generated = stage == "after"
            rows = []
            size = storage(settings)
            print(f"Running {stage} on {len(keys)} questions", flush=True)
            with patch.object(httpx, "post", track), monitor(interval=0.2) as resources:
                for key in keys:
                    case = cases[key]
                    usage.clear()
                    data, ids, times = measured_search(client, case.query, capture, generate=generated)
                    if data.intent != "search" or "embedding" not in times:
                        raise RuntimeError(f"Hybrid search did not run for {key}.")
                    rows.append({
                        "case": key, "query": case.query, "relevant": sorted(case.relevant),
                        "ids": ids, "ms": times, **usage,
                        "status": data.answer_status or ("retrieved" if data.results else "no_results"),
                        "claims": claims_for_review(data, case.relevant),
                    })
            report[stage] = {
                "resources": resources, "storage": size,
                "requests_per_s": len(rows) / resources["wall_s"],
                "ms": {k: distribution(r["ms"][k] for r in rows) for k in ("http", "retrieval")},
                "quality": quality(cases, {r["case"]: r["ids"] for r in rows}),
                "rows": rows,
            }
    before, after = report["before"]["rows"], report["after"]["rows"]
    report["changed_ids"] = [b["case"] for a, b in zip(before, after) if a["ids"] != b["ids"]]
    report["answer_scores"] = answer_scores(after)
    report["provider_ms"] = distribution(r["provider_ms"] for r in after if "provider_ms" in r)
    report["generation_path_http_ms"] = distribution(r["ms"]["http"] for r in after if "provider_ms" in r)
    report["tokens"] = {k: sum(r.get("tokens", {}).get(k, 0) for r in after)
                        for k in sorted({k for r in after for k in r.get("tokens", {})})}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["test", "validation"], default="test")
    parser.add_argument("--output", type=Path, default=BACKEND / "private-data" / "answers")
    parser.add_argument("--review", type=Path, help="Score an existing run offline with a review JSON file.")
    args = parser.parse_args()
    path = args.output / f"{args.split}.json"
    if args.review:
        report = json.loads(path.read_text(encoding="utf-8"))
        review = json.loads(args.review.read_text(encoding="utf-8"))
        print(json.dumps(reviewed_scores(report, review), indent=2))
        return
    report = run(args.split)
    args.output.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["answer_scores"], indent=2))
    print("Saved timings, citations and claims to", path)


if __name__ == "__main__":
    main()
