"""Reproduce the pre-generation benchmark with the configured local hybrid adapter."""

import argparse
import csv
import json
import math
import platform
import random
import socket
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from statistics import mean
from threading import Thread
from time import perf_counter, sleep
from unittest.mock import patch

from .core.config import BACKEND
from .evaluate import Case, metrics, passage_ids
from .schemas import SearchResponse

DATASETS = {
    "development": "hybrid.json",
    "validation": "hybrid_validation.json",
    "test": "hybrid_test.json",
}
K = 5


def distribution(values):
    """Nearest-rank percentiles, using only calls that ran."""
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        return {"n": 0}
    return {
        "n": n, "mean": mean(ordered),
        "p50": ordered[math.ceil(n * 0.50) - 1],
        "p95": ordered[math.ceil(n * 0.95) - 1],
        "max": ordered[-1],
    }


def quality(cases, records):
    report = {}
    for stage in ("raw", "checked", "context"):
        rows = [(cases[key].relevant, result[stage]) for key, result in records.items()]
        scores = metrics(rows, K)
        pos, neg = scores["answerable"], scores["unanswerable"]
        scores["hit_rate"] = scores["hits"] / pos if pos else None
        scores["rejection_rate"] = 1 - scores["false_matches"] / neg if neg else None
        scores["missed_cases"] = [
            key for key, result in records.items()
            if cases[key].relevant and cases[key].relevant.isdisjoint(result[stage])
        ]
        scores["false_match_cases"] = [
            key for key, result in records.items()
            if not cases[key].relevant and result[stage]
        ]
        report[stage] = scores
    return report


@contextmanager
def local_api(app):
    import httpx
    import uvicorn

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        start = perf_counter()
        thread.start()
        try:
            while not server.started:
                if not thread.is_alive() or perf_counter() - start > 300:
                    raise RuntimeError("Benchmark API failed to start within five minutes.")
                sleep(0.01)
            startup = perf_counter() - start
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=90
            ) as client:
                yield client, startup
        finally:
            server.should_exit = True
            thread.join(timeout=10)


@contextmanager
def instrument(service):
    """Only this isolated single-client process sees the temporary timing wrappers."""
    from .services import chat, hybrid

    timings, raw = {}, []

    def timed(fn, name):
        @wraps(fn)
        def call(*args, **kwargs):
            start = perf_counter()
            result = fn(*args, **kwargs)
            timings[name] = (perf_counter() - start) * 1000
            if name == "retrieval":
                raw.extend(passage_ids(result.results))
            return result
        return call

    with ExitStack() as stack:
        for module, attr, name in (
            (chat, "classify_query", "intent"),
            (service, "search", "retrieval"),
            (hybrid, "embed_query", "embedding"),
            (hybrid, "dense_search", "vector"),
            (hybrid, "keyword_search", "bm25"),
            (hybrid, "rrf_fuse", "rrf"),
            (chat, "select_evidence", "relevance"),
            (chat, "prepare_context", "context"),
        ):
            stack.enter_context(patch.object(module, attr, timed(getattr(module, attr), name)))
        yield timings, raw


def measured_search(client, query, capture, *, generate=False):
    timings, raw = capture
    timings.clear()
    raw.clear()
    payload = {"query": query, "top_k": K, "include_context": True}
    if generate:
        payload["generate_answer"] = True
    start = perf_counter()
    response = client.post("/api/v1/search", json=payload)
    timings["http"] = (perf_counter() - start) * 1000
    response.raise_for_status()
    data = SearchResponse.model_validate_json(response.content)
    if data.mode != "hybrid" or data.query != query:
        raise RuntimeError("Unexpected benchmark response.")
    ranks = data.context.source_ranks if data.context else []
    selected = [hit for hit in data.results if hit.rank in ranks]
    if [hit.rank for hit in selected] != ranks:
        raise RuntimeError("Context citation mismatch.")
    ids = {"raw": raw.copy(), "checked": passage_ids(data.results),
           "context": passage_ids(selected)}
    return data, ids, timings.copy()


def request(client, query, capture):
    data, ids, times = measured_search(client, query, capture)
    return data.intent, ids, times


def run(repeats):
    import psutil

    from .benchmark_resources import MIB, monitor, storage
    from .main import app
    from .services import hybrid

    service = app.state.retrieval
    if service.settings.search_mode != "hybrid" or service.hybrid is not hybrid.search:
        raise RuntimeError("Configure hybrid mode with app.services.hybrid:search.")

    cases = {}
    for split, filename in DATASETS.items():
        content = json.loads((BACKEND / "evaluation" / filename).read_text(encoding="utf-8"))
        for index, row in enumerate(content, 1):
            cases[f"{split}-{index:02}"] = Case.model_validate(row)

    proc = psutil.Process()
    report = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(), "python": platform.python_version(),
        "physical_cores": psutil.cpu_count(logical=False),
        "storage": storage(service.settings),
        "model": hybrid.EMBED_MODEL_NAME, "k": K, "rounds": repeats,
        "before_startup_mib": proc.memory_info().rss / MIB,
    }
    records, rows, changes = {}, [], []
    with local_api(app) as (client, startup), instrument(service) as capture:
        report["startup_s"] = startup
        report["device"] = str(hybrid._get_embedder().device)
        report["after_startup_mib"] = proc.memory_info().rss / MIB
        _, _, warm = request(client, "What is the liquidity coverage ratio?", capture)
        report["warmup_request_ms"] = warm["http"]
        print("Ready. Starting serial HTTP benchmark.", flush=True)
        with monitor() as resources:
            for iteration in range(1, repeats + 1):
                keys = list(cases)
                random.Random(iteration).shuffle(keys)
                for key in keys:
                    intent, ids, times = request(client, cases[key].query, capture)
                    if intent != "search" or "embedding" not in times:
                        raise RuntimeError(f"Expected hybrid search for {key}.")
                    if records.setdefault(key, ids) != ids:
                        changes.append([iteration, key])
                    rows.append({"round": iteration, "case": key, **times})
                print(f"Finished pass {iteration} of {repeats}.", flush=True)

        report["resources"] = resources
        report["serial_requests_per_s"] = len(rows) / resources["wall_s"]
        # Separate control group. Never dilute the search timing with preset replies.
        controls = []
        for text in ["Hello!", "Thanks", "Okay", "Goodbye", "Who is Messi?"] * 5:
            intent, _, times = request(client, text, capture)
            if intent == "search" or "retrieval" in times:
                raise RuntimeError("Unexpected retrieval for a preset reply.")
            controls.append(times["http"])
        report["preset_http_ms"] = distribution(controls)

    report["different_repeats"] = changes
    report["quality"] = {
        split: quality(cases, {k: v for k, v in records.items() if k.startswith(split + "-")})
        for split in DATASETS
    }
    report["quality"]["pooled"] = quality(cases, records)
    report["ms"] = {
        name: distribution(row[name] for row in rows if name in row)
        for name in ("intent", "embedding", "vector", "bm25", "rrf", "retrieval",
                     "relevance", "context", "http")
    }
    report["by_round_http_ms"] = [
        distribution(r["http"] for r in rows if r["round"] == i)
        for i in range(1, repeats + 1)
    ]
    report["first_pass_ids"] = records
    return report, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=BACKEND / "private-data" / "baseline")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Use at least one pass.")
    report, rows = run(args.repeats)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "summary.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    with (args.output / "timings.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["round", "case", *report["ms"]])
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({k: v for k, v in report.items() if k != "first_pass_ids"}, indent=2))


if __name__ == "__main__":
    main()
