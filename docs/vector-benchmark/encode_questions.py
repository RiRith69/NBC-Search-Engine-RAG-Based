"""Encode public evaluation questions once, outside the timed vector search."""
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

from app.services import hybrid


def questions():
    result = []
    for suffix in ("", "_validation", "_test"):
        path = ROOT / "backend/evaluation" / f"hybrid{suffix}.json"
        result.extend(case["query"] for case in json.loads(path.read_text(encoding="utf8")))
    return result


if __name__ == "__main__":
    queries = questions()
    corpus = np.load(ROOT / "RAG/data/embeddings/nbc_bge_m3_embeddings.npy", mmap_mode="r")
    vectors = np.stack([hybrid.embed_query(q, corpus.shape[1]) for q in queries])
    path = ROOT / "backend/private-data/vector-benchmark/queries.npz"
    path.parent.mkdir(exist_ok=True, parents=True)
    np.savez(path, vectors=vectors, queries=np.array(queries), model=hybrid.EMBED_MODEL_NAME)
    print(f"Cached {vectors.shape} query embeddings using {hybrid.EMBED_MODEL_NAME}")

