"""Measure keyword feature generation in memory and read saved notebook cell timings."""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "RAG" / "src"))
from keyword_search.preprocess import preprocess
from app.core.config import Settings
from app.database.connection import read_only


def build(rows):
    result = {}
    for row in rows:
        tokens = preprocess(row["content"])
        result[row["chunk_id"]] = (len(tokens), dict(Counter(tokens)))
    return result


def main():
    with read_only(Settings()) as conn:
        rows = conn.execute(
            "SELECT chunk_id, content, length, term_freqs FROM chunks ORDER BY chunk_id"
        ).fetchall()
    observed = []
    for _ in range(3):
        start = perf_counter()
        data = build(rows)
        observed.append(perf_counter() - start)
        if any(data[r["chunk_id"]] != (r["length"], r["term_freqs"]) for r in rows):
            raise ValueError("Regenerated keyword statistics differ from stored inputs.")
        del data
    notebook = ROOT / "RAG/src/dense_search/dense_vector_search.ipynb"
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    historical = {}
    for i, check in [(4, "model.encode("), (10, "collection.add(")]:
        cell = cells[i]
        meta = cell["metadata"]["executionInfo"]
        if check not in "".join(cell["source"]) or meta["status"] != "ok":
            raise ValueError("Check notebook cell metadata.")
        historical[f"cell_{i}_elapsed_ms"] = meta["elapsed"]
    print(json.dumps({
        "chunks": len(rows), "keyword_runs_seconds": observed,
        "keyword_median_seconds": statistics.median(observed),
        "stored_keywords_match": True, "historical_colab": historical,
    }, indent=2))


if __name__ == "__main__":
    main()
