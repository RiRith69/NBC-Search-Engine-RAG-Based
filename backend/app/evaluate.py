"""Evaluate retrieval, the no-match decision and prepared context on labeled searches."""

import argparse
import json
from statistics import mean

from pydantic import BaseModel, Field, TypeAdapter

from .core.config import BACKEND, Settings
from .schemas import Result, SearchRequest
from .services.chat import check_results
from .services.intent import classify_query
from .services.retrieval import RetrievalService


class Case(BaseModel):
    query: str = Field(min_length=1)
    relevant: set[str]  # Empty means the collection has no supporting passage.


def passage_ids(results: list[Result]) -> list[str]:
    return [
        str(hit.chunk_id if hit.chunk_id is not None else hit.source_filename)
        for hit in results
    ]


def metrics(rows: list[tuple[set[str], list[str]]], k: int) -> dict:
    """Macro-average ranking metrics over answerable cases. Missing slots score zero."""
    precision, recall, reciprocal_rank, false_matches = [], [], [], []
    for expected, returned in rows:
        top = returned[:k]
        if not expected:
            false_matches.append(bool(top))
            continue
        matched = expected.intersection(top)
        precision.append(len(matched) / k)
        recall.append(len(matched) / len(expected))
        first = next((i for i, key in enumerate(top, 1) if key in expected), None)
        reciprocal_rank.append(1 / first if first else 0)

    return {
        "answerable": len(recall),
        "hits": sum(value > 0 for value in recall),
        f"precision@{k}": round(mean(precision), 4) if precision else None,
        f"recall@{k}": round(mean(recall), 4) if recall else None,
        f"MRR@{k}": round(mean(reciprocal_rank), 4) if reciprocal_rank else None,
        "unanswerable": len(false_matches),
        "false_matches": sum(false_matches),
    }


def evaluate(service: RetrievalService, cases: list[Case], k: int) -> dict:
    stages = {"raw": [], "checked": [], "context": []}
    failures = []
    for case in cases:
        request = SearchRequest(query=case.query, top_k=k, include_context=True)
        intent, topic = classify_query(request.query)
        if intent != "search":
            raise ValueError(f"Evaluation expects search queries, got {intent} for {case.query!r}")
        raw = service.search(request)
        checked = check_results(topic, raw, include_context=True)
        ranks = checked.context.source_ranks if checked.context else []
        selected = [hit for hit in checked.results if hit.rank in ranks]
        for stage, results in (
            ("raw", raw.results), ("checked", checked.results), ("context", selected)
        ):
            keys = passage_ids(results)
            stages[stage].append((case.relevant, keys))
            missed = case.relevant.isdisjoint(keys) if case.relevant else bool(keys)
            if stage != "raw" and missed:
                failures.append({"query": case.query, "stage": stage, "returned": keys})

    return {
        "mode": service.settings.search_mode,
        "top_k": k,
        **{name: metrics(rows, k) for name, rows in stages.items()},
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["sample", "hybrid"], default="sample")
    parser.add_argument("--split", choices=["development", "validation", "test"], default="development")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    if args.split != "development" and args.mode != "hybrid":
        parser.error("Validation and test splits require --mode hybrid")
    suffix = "" if args.split == "development" else f"_{args.split}"
    filename = f"{args.mode}{suffix}.json"
    path = BACKEND / "evaluation" / filename
    cases = TypeAdapter(list[Case]).validate_json(path.read_text(encoding="utf-8"))
    service = RetrievalService(Settings(search_mode=args.mode))
    print(json.dumps({"dataset": filename, **evaluate(service, cases, args.top_k)}, indent=2))


if __name__ == "__main__":
    main()
