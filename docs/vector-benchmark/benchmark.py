"""Time exact and FAISS HNSW cosine search on normalized float32 vectors only."""
import argparse
import csv
import gc
import json
import os
from pathlib import Path
import platform
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "backend/private-data"
EXTRA = PRIVATE / "vector-benchmark-deps"
if EXTRA.exists():
    sys.path.insert(0, str(EXTRA))
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import faiss
from threadpoolctl import threadpool_limits

K = 5
DIM = 128
SIZES = (1_000, 10_000, 100_000)
EFS = (8, 32, 128)
RUNS = 3


def brute_force_topk(matrix, query, k=K):
    if not 1 <= k <= len(matrix):
        raise ValueError("k must be between 1 and the number of vectors")
    scores = matrix @ query
    indices = np.argpartition(-scores, k - 1)[:k]
    return indices[np.argsort(-scores[indices])]


def unit(x):
    x = np.ascontiguousarray(x, dtype=np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    return x


def recall(truth, found):
    return statistics.mean(len(set(a).intersection(b)) / K for a, b in zip(truth, found, strict=True))


def scaling(rng):
    rows = []
    for n in SIZES:
        matrix = unit(rng.standard_normal((n, DIM)))
        q = matrix[0]
        assert brute_force_topk(matrix, q, 10)[0] == 0
        start = perf_counter()
        for _ in range(20):
            brute_force_topk(matrix, q, 10)
        ms = (perf_counter() - start) * 1000 / 20
        rows.append(dict(vectors=n, dimensions=DIM, k=10, calls=20, ms_per_query=ms,
                         matrix_MB=matrix.nbytes / 1e6))
    return rows


def clustered(rng, n):
    centers = rng.standard_normal((200, DIM)).astype("float32")
    v = unit(centers[rng.integers(0, 200, n)] + 0.35 * rng.standard_normal((n, DIM)))
    # Preserve the original 200 queries, then generate 800 extra queries.
    def sample(count):
        origins = rng.choice(n, count, replace=False)
        noise = rng.standard_normal((count, DIM)).astype("float32")
        return unit(v[origins] + 0.05 * noise)
    return v, np.vstack([sample(200), sample(800)])


def measure(label, v, queries, phases, details):
    for a in (v, queries):
        assert a.dtype == np.float32 and a.flags.c_contiguous
        assert np.allclose(np.linalg.norm(a, axis=1), 1, atol=1e-5)
    n, dims = v.shape
    start = perf_counter()
    index = faiss.IndexHNSWFlat(dims, 32, faiss.METRIC_INNER_PRODUCT)
    index.hnsw.efConstruction = 100
    index.add(v)
    build_s = perf_counter() - start
    assert index.ntotal == n
    index_bytes = faiss.serialize_index(index).nbytes
    print(f"{label} {n} x {dims}, HNSW build {build_s:.3f} s", flush=True)
    # Warm both methods and measure one query per call on the same CPU thread.
    for q in queries[:20]:
        brute_force_topk(v, q)
    runs = []
    for r in range(RUNS):
        start = perf_counter()
        exact = [brute_force_topk(v, q) for q in queries]
        elapsed = perf_counter() - start
        runs.append(1000 * elapsed / len(queries))
        if r == 0:
            truth = np.stack(exact)
        else:
            assert np.array_equal(truth, np.stack(exact))
    brute_ms = statistics.median(runs)
    meta = dict(dataset=label, vectors=n, dimensions=dims, queries=len(queries),
                matrix_MB=v.nbytes / 1e6, index_MB=index_bytes / 1e6,
                build_seconds=build_s, brute_ms=brute_ms)
    phases.append(dict(**meta, method="NumPy", efSearch="", serial_ms=runs))
    for q, ids in zip(queries[:3], truth[:3]):
        # Full sort as an independent check of argpartition, allowing tied IDs.
        scores = v @ q
        assert np.allclose(scores[ids], np.sort(scores)[-K:][::-1])
    settings = {ef: {"serial": [], "batch": []} for ef in EFS}
    for r in range(RUNS):
        for ef in EFS[r:] + EFS[:r]:
            index.hnsw.efSearch = ef
            index.search(queries[:20], K)
            start = perf_counter()
            single = [index.search(queries[i:i+1], K)[1][0] for i in range(len(queries))]
            settings[ef]["serial"].append((perf_counter() - start) * 1000 / len(queries))
            start = perf_counter()
            _, batch = index.search(queries, K)
            settings[ef]["batch"].append((perf_counter() - start) * 1000 / len(queries))
            assert np.array_equal(np.stack(single), batch)
            assert np.all((batch >= 0) & (batch < n))
            if r == 0:
                settings[ef]["found"] = batch
            else:
                assert np.array_equal(settings[ef]["found"], batch)
    rows = []
    for ef, results in settings.items():
        ms = statistics.median(results["serial"])
        found = results["found"]
        phases.append(dict(**meta, method="HNSW", efSearch=ef, serial_ms=results["serial"],
                           batch_ms=results["batch"]))
        rows.append(dict(**meta, efSearch=ef, ms_per_query=ms,
                         batched_ms_per_query=statistics.median(results["batch"]),
                         recall_at_5=recall(truth, found), speedup=brute_ms/ms))
        for i, (ids, hits) in enumerate(zip(truth, found)):
            details.append([label, n, i + 1, ef, " ".join(map(str, ids)),
                            " ".join(map(str, hits)), len(set(ids) & set(hits))])
        print(f"efSearch={ef}: {ms:.5f} ms, recall {rows[-1]['recall_at_5']:.5f}", flush=True)
    if label == "synthetic" and n == SIZES[-1]:
        # Match the workload in the supplied example, changing K from 10 to 5.
        subset = queries[:200]
        start = perf_counter()
        first = np.stack([brute_force_topk(v, q) for q in subset])
        exact_ms = (perf_counter() - start) * 1000 / len(subset)
        assert np.array_equal(first, truth[:200])
        for ef in EFS:
            index.hnsw.efSearch = ef
            index.search(subset[:20], K)
            start = perf_counter()
            _, ids = index.search(subset, K)
            elapsed = (perf_counter() - start) * 1000 / len(subset)
            assert np.array_equal(ids, settings[ef]["found"][:200])
            rows.append(dict(meta, queries=len(subset), brute_ms=exact_ms, efSearch=ef,
                             ms_per_query=None, batched_ms_per_query=elapsed,
                             recall_at_5=recall(first, ids), speedup=None))
    return rows


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--synthetic-only", action="store_true")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    faiss.omp_set_num_threads(1)
    rng = np.random.default_rng(0)
    phases, details, rows = [], [], []
    with threadpool_limits(limits=1):
        scale = scaling(rng)
        write_csv(out / "scaling.csv", scale)
        for n in SIZES:
            # Independent small sets leave the state for 100k identical to the example.
            v, q = clustered(rng if n == SIZES[-1] else np.random.default_rng(n), n)
            rows.extend(measure("synthetic", v, q, phases, details))
            del v, q
            gc.collect()
        if not args.synthetic_only:
            v = np.load(ROOT / "RAG/data/embeddings/nbc_bge_m3_embeddings.npy")
            with np.load(PRIVATE / "vector-benchmark/queries.npz") as data:
                q = data["vectors"]
                assert str(data["model"]) == "BAAI/bge-m3"
                expected = [case["query"] for suffix in ("", "_validation", "_test")
                            for case in json.loads((ROOT / "backend/evaluation" /
                                f"hybrid{suffix}.json").read_text(encoding="utf8"))]
                assert expected == data["queries"].tolist() and len(q) == len(expected)
            rows.extend(measure("NBC", v, q, phases, details))
    write_csv(out / "hnsw.csv", rows)
    with (out / "neighbors.csv").open("w", newline="", encoding="utf8") as fp:
        writer = csv.writer(fp)
        writer.writerow(["dataset", "vectors", "query_number", "efSearch",
                         "exact_row_ids", "hnsw_row_ids", "matches_at_5"])
        writer.writerows(details)
    metadata = dict(python=platform.python_version(), numpy=np.__version__,
                    faiss=getattr(faiss, "__version__", "unknown"), platform=platform.system(),
                    threads=1, M=32, efConstruction=100, top_k=K, trials=phases,
                    projected_seconds=scale[-1]["ms_per_query"] / 1000 *
                    (100_000_000 / SIZES[-1]) * (384 / DIM),
                    projected_GB=100_000_000 * 384 * 4 / 1e9)
    (out / "measurements.json").write_text(json.dumps(metadata, indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    main()
