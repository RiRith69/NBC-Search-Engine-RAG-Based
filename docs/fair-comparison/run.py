"""Reproduce the retrieval comparison with read-only PostgreSQL and no Gemini calls."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
from datetime import datetime, timezone
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from app.benchmark import DATASETS, K, distribution
from app.benchmark_resources import storage
from app.core.config import Settings
from app.database.connection import read_only
from app.services import hybrid
from app.services.evidence import enrich

METHODS = ["bm25", "dense", "rrf", "rules"]


def score(ranked, relevant):
    """Binary judgments. Average precision uses all known positives as denominator."""
    if not relevant:
        return None, None
    if len(set(ranked)) != len(ranked):
        raise ValueError("Duplicate passage in ranking")
    positions = [i for i, key in enumerate(ranked[:K], 1) if key in relevant]
    ap = sum(n / rank for n, rank in enumerate(positions, 1)) / len(relevant)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(K, len(relevant)) + 1))
    return ap, sum(1 / math.log2(i + 1) for i in positions) / ideal


def retrieve(conn, method, query, stats):
    # Same connection and result format for every variant. Time each independently.
    n, avg, dim = stats
    if method != "bm25":
        vector = hybrid.embed_query(query, dim)
        dense = hybrid.dense_search(vector, hybrid.CANDIDATES, conn)
        if method == "dense" or not dense:
            return dense[:K]
    keywords = hybrid.keyword_search(query, hybrid.CANDIDATES, conn, n, avg)
    if method == "bm25":
        return keywords[:K]
    candidates = {hit["id"] for hit in dense}
    retained = [hit for hit in keywords if hit["id"] in candidates]
    hits = hybrid.rrf_fuse(dense, retained, k=hybrid.RRF_K, top_k=K)
    return enrich(query, hits, conn) if method == "rules" else hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Use a new directory for each run.")
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=False)
    settings = Settings()
    cases = {}
    for split, filename in DATASETS.items():
        questions = json.loads((ROOT / "backend" / "evaluation" / filename).read_text("utf8"))
        for i, q in enumerate(questions, 1):
            cases[f"{split}-{i:02}"] = q
    report = {"utc": datetime.now(timezone.utc).isoformat(), "k": K,
              "storage": storage(settings), "queries": cases, "rounds": 3}
    if len({q["query"] for q in cases.values()}) != len(cases):
        raise ValueError("Repeated question")
    hybrid.warmup()
    report["device"] = str(hybrid._get_embedder().device)
    from huggingface_hub.constants import HF_HUB_CACHE
    cache = Path(HF_HUB_CACHE) / "models--BAAI--bge-m3"
    revision = (cache / "refs" / "main").read_text().strip()
    snapshot = cache / "snapshots" / revision
    report["cached_revision"] = revision
    report["model_files"] = {f.name: f.stat().st_size for f in snapshot.iterdir()
                             if f.suffix in {".safetensors", ".bin"}}
    timed, records, changes = [], {}, []
    with read_only(settings) as conn:
        hybrid.register_vector(conn)
        conn.execute("SET LOCAL hnsw.ef_search = 100")
        stats = hybrid._get_corpus_stats(conn)
        report["column_bytes"] = conn.execute(
            "SELECT sum(pg_column_size(embedding)) AS vectors, "
            "sum(pg_column_size(term_freqs)+pg_column_size(length)) AS keyword FROM chunks"
        ).fetchone()
        valid = {r["chunk_id"] for r in conn.execute("SELECT chunk_id FROM chunks")}
        for case in cases.values():
            if not set(case["relevant"]) <= valid:
                raise ValueError("Unknown label")
            # Warm term statistics for any method that needs them.
            hybrid._document_frequencies(set(hybrid.preprocess(case["query"])), conn)
        for method in METHODS:
            retrieve(conn, method, "What is the liquidity coverage ratio?", stats)
        for rnd in range(report["rounds"]):
            rng = random.Random(100 + rnd)
            keys = list(cases)
            rng.shuffle(keys)
            for key in keys:
                order = METHODS.copy()
                rng.shuffle(order)
                case = cases[key]
                for method in order:
                    start = perf_counter()
                    hits = retrieve(conn, method, case["query"], stats)
                    ms = (perf_counter() - start) * 1000
                    ids = [hit["id"] for hit in hits]
                    first = records.setdefault(key, {}).setdefault(method, ids)
                    if first != ids:
                        changes.append([rnd + 1, key, method])
                    timed.append([rnd + 1, key, method, ms])
            print("Completed pass", rnd + 1, flush=True)
    report["rankings"] = records
    report["changed_rankings"] = changes
    report["metrics"] = {}
    with (out / "per-query.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "question", "labels", "method", "ap5", "ndcg5",
                         "mean_ms", "ranked_chunk_ids"])
        for method in METHODS:
            by_case = {}
            for key, case in cases.items():
                ids = records[key][method]
                ap, ndcg = score(ids, set(case["relevant"]))
                times = [ms for _, q, m, ms in timed if q == key and m == method]
                writer.writerow([key, case["query"], " ".join(case["relevant"]), method,
                                 ap, ndcg, statistics.mean(times), " ".join(ids)])
                if ap is not None:
                    by_case[key] = (ap, ndcg)
            report["metrics"][method] = {}
            for split in [*DATASETS, "pooled"]:
                metrics = [v for key, v in by_case.items() if split == "pooled" or key.startswith(split)]
                times = [ms for _, key, m, ms in timed
                         if m == method and (split == "pooled" or key.startswith(split))]
                report["metrics"][method][split] = {
                    "answerable": len(metrics), "map5": statistics.mean(x[0] for x in metrics),
                    "ndcg5": statistics.mean(x[1] for x in metrics),
                    "ms": distribution(times),
                }
            print(method, report["metrics"][method]["pooled"])
    with (out / "timings.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["round", "case", "method", "ms"])
        writer.writerows(timed)
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
