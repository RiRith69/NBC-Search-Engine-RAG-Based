"""Hybrid retrieval adapter (BAAI/bge-m3 dense + BM25 + RRF) for FastAPI.

Reuses the exact preprocessing, scoring formula, and RRF fusion parameters from
RAG/src/rrf_fuse/integrated_rrf_search.ipynb while obeying the read-only
connection and response schema contract defined in app.services.retrieval.
"""

from __future__ import annotations

import logging
import math
import sys
import threading
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote, unquote, urlsplit

import numpy as np
from pgvector.psycopg import register_vector
from psycopg import sql

from ..core.config import BACKEND

# Reuse the exact preprocessing function that produced chunks.term_freqs in PostgreSQL.
RAG_SRC = BACKEND.parent / "RAG" / "src"
if str(RAG_SRC) not in sys.path:
    sys.path.insert(0, str(RAG_SRC))
from keyword_search.preprocess import preprocess  # noqa: E402

# Retrieval parameters matching RAG/src/rrf_fuse/integrated_rrf_search.ipynb.
TABLE_NAME = "chunks"
TABLE = sql.Identifier(TABLE_NAME)
EMBED_MODEL_NAME = "BAAI/bge-m3"
QUERY_PREFIX = ""
NORMALIZE_EMBEDDINGS = True

CANDIDATES = 50
RRF_K = 60
W_DENSE = 1.0
W_KEYWORD = 1.0
HNSW_EF_SEARCH = 100
DENSE_MAX_COSINE_DISTANCE = 0.65

BM25_K1 = 1.5
BM25_B = 0.75
DF_CACHE_ENABLED = True

ALLOWED_SOURCE_HOSTS = {"nbc.gov.kh", "www.nbc.gov.kh", "web.nbc.gov.kh"}
NBC_PDF_BASE_URL = "https://www.nbc.gov.kh/files/legislation/prakas/latest/en"
LEGACY_NBC_PDF_PATH = "/download_files/legislation/prakas_eng/"

_STATE_LOCK = threading.Lock()
_EMBEDDER: Any = None
_CORPUS_STATS: tuple[int, float, int] | None = None  # (n_chunks, avg_length, db_dim)
_DF_CACHE: dict[str, int] = {}
logger = logging.getLogger(__name__)


def _get_embedder():
    """Load the embedding model lazily on the first search request."""
    global _EMBEDDER
    if _EMBEDDER is None:
        with _STATE_LOCK:
            if _EMBEDDER is None:
                from sentence_transformers import SentenceTransformer

                _EMBEDDER = SentenceTransformer(EMBED_MODEL_NAME)
    return _EMBEDDER


def _get_corpus_stats(connection) -> tuple[int, float, int]:
    """Read and cache chunk count, average token length, and vector dimension."""
    global _CORPUS_STATS
    if _CORPUS_STATS is None:
        with _STATE_LOCK:
            if _CORPUS_STATS is None:
                statement = sql.SQL(
                    """
                    SELECT count(*) AS n_chunks,
                           avg(length)::float8 AS avg_length,
                           min(vector_dims(embedding)) AS min_dim,
                           max(vector_dims(embedding)) AS max_dim
                    FROM {}
                    """
                ).format(TABLE)
                with connection.cursor() as cursor:
                    cursor.execute(statement)
                    row = cursor.fetchone()
                if not row or not row["n_chunks"] or not row["avg_length"]:
                    raise ValueError(f"The {TABLE_NAME!r} table has no indexed chunks.")
                if row["min_dim"] != row["max_dim"]:
                    raise ValueError("Inconsistent embedding dimensions in chunks table.")
                _CORPUS_STATS = (
                    int(row["n_chunks"]),
                    float(row["avg_length"]),
                    int(row["min_dim"]),
                )
    return _CORPUS_STATS


def embed_query(query: str, expected_dim: int) -> np.ndarray:
    """Encode a user question with BAAI/bge-m3 and validate its dimension."""
    embedder = _get_embedder()
    vector = embedder.encode(
        [QUERY_PREFIX + query.strip()],
        normalize_embeddings=NORMALIZE_EMBEDDINGS,
        convert_to_numpy=True,
    )[0]
    vector = np.asarray(vector, dtype=np.float32)
    if vector.shape != (expected_dim,):
        raise ValueError(
            f"Embedding dimension {vector.shape} does not match database dimension {expected_dim}."
        )
    return vector


def warmup() -> None:
    """Load BGE-M3 and run one small encode before the API accepts searches."""
    logger.info("Loading BAAI/bge-m3; the first startup may download model weights.")
    embedder = _get_embedder()
    embedder.encode(
        ["warmup"],
        normalize_embeddings=NORMALIZE_EMBEDDINGS,
        convert_to_numpy=True,
    )


def _official_pdf_url(filename: str) -> str:
    return f"{NBC_PDF_BASE_URL}/{quote(filename, safe='-._~()')}"


def _split_source(raw_source: str | None) -> tuple[str | None, str | None]:
    """Map stored URLs or PDF filenames to a safe filename and official NBC PDF URL."""
    value = str(raw_source).strip() if raw_source is not None else ""
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        if parsed.scheme == "https" and parsed.netloc.lower() in ALLOWED_SOURCE_HOSTS:
            filename = unquote(PurePosixPath(parsed.path).name)
            if (
                parsed.path.startswith(LEGACY_NBC_PDF_PATH)
                and filename.lower().endswith(".pdf")
            ):
                url = _official_pdf_url(filename)
                if parsed.fragment:
                    url += f"#{parsed.fragment}"
                return filename, url
            return filename or None, value
        return PurePosixPath(parsed.path).name or None, None

    filename = PurePosixPath(value.replace("\\", "/")).name if value else None
    if (
        filename
        and filename.lower().endswith(".pdf")
        and "/" not in value
        and "\\" not in value
    ):
        return filename, _official_pdf_url(filename)
    return filename or None, None


def dense_search(query_vector: np.ndarray, limit: int, connection) -> list[dict[str, Any]]:
    """Retrieve nearest chunks by pgvector cosine distance (<=>)."""
    statement = sql.SQL(
        """
        SELECT c.chunk_id, c.content, c.embedding <=> %s AS distance,
               c.document_id, c.prakas_no, c.page_number, c.source_url
        FROM {} AS c
        WHERE c.embedding <=> %s <= %s
        ORDER BY c.embedding <=> %s ASC, c.chunk_id ASC
        LIMIT %s
        """
    ).format(TABLE)
    with connection.cursor() as cursor:
        cursor.execute(
            statement,
            (
                query_vector,
                query_vector,
                DENSE_MAX_COSINE_DISTANCE,
                query_vector,
                int(limit),
            ),
        )
        rows = cursor.fetchall()

    return [
        {
            "id": row["chunk_id"],
            "content": row["content"],
            "score": float(row["distance"]),
            "document_id": row["document_id"],
            "prakas_no": row["prakas_no"],
            "page_number": row["page_number"],
            "source_url": row["source_url"],
        }
        for row in rows
    ]


def _document_frequencies(terms: list[str], connection) -> dict[str, int]:
    """Count chunks containing each preprocessed term (cached in memory)."""
    frequencies: dict[str, int] = {}
    statement = sql.SQL("SELECT count(*) AS df FROM {} WHERE term_freqs ? %s").format(TABLE)
    with connection.cursor() as cursor:
        for term in terms:
            if DF_CACHE_ENABLED:
                with _STATE_LOCK:
                    cached = _DF_CACHE.get(term)
                if cached is not None:
                    frequencies[term] = cached
                    continue
            cursor.execute(statement, (term,))
            df = int(cursor.fetchone()["df"])
            frequencies[term] = df
            if DF_CACHE_ENABLED:
                with _STATE_LOCK:
                    _DF_CACHE[term] = df
    return frequencies


def _bm25_idf(document_frequency: int, n_chunks: int) -> float:
    return math.log(
        1.0 + (n_chunks - document_frequency + 0.5) / (document_frequency + 0.5)
    )


def keyword_search(
    query: str,
    limit: int,
    connection,
    n_chunks: int,
    avg_chunk_length: float,
) -> list[dict[str, Any]]:
    """Retrieve top chunks by BM25 computed from stored term_freqs JSONB."""
    terms = sorted(set(preprocess(query)))
    if not terms:
        return []

    dfs = _document_frequencies(terms, connection)
    terms = [term for term in terms if dfs[term] > 0]
    if not terms:
        return []

    idfs = [_bm25_idf(dfs[term], n_chunks) for term in terms]
    statement = sql.SQL(
        """
        SELECT c.chunk_id, c.content,
               SUM(q.idf * (f.tf * (%s + 1.0)) /
                   (f.tf + %s * (1.0 - %s + %s * c.length::float8 / %s))) AS bm25_score,
               c.document_id, c.prakas_no, c.page_number, c.source_url
        FROM {} AS c
        CROSS JOIN unnest(%s::text[], %s::float8[]) AS q(term, idf)
        CROSS JOIN LATERAL (SELECT (c.term_freqs ->> q.term)::float8 AS tf) AS f
        WHERE c.term_freqs ?| %s::text[]
        GROUP BY c.chunk_id, c.content, c.document_id,
                 c.prakas_no, c.page_number, c.source_url
        ORDER BY bm25_score DESC, c.chunk_id ASC
        LIMIT %s
        """
    ).format(TABLE)
    params = (
        float(BM25_K1),
        float(BM25_K1),
        float(BM25_B),
        float(BM25_B),
        float(avg_chunk_length),
        terms,
        idfs,
        terms,
        int(limit),
    )
    with connection.cursor() as cursor:
        cursor.execute(statement, params)
        rows = cursor.fetchall()

    return [
        {
            "id": row["chunk_id"],
            "content": row["content"],
            "score": float(row["bm25_score"]),
            "document_id": row["document_id"],
            "prakas_no": row["prakas_no"],
            "page_number": row["page_number"],
            "source_url": row["source_url"],
        }
        for row in rows
    ]


def rrf_fuse(
    dense_results: list[dict[str, Any]],
    keyword_results: list[dict[str, Any]],
    k: int = RRF_K,
    top_k: int = 5,
    dense_weight: float = W_DENSE,
    keyword_weight: float = W_KEYWORD,
) -> list[dict[str, Any]]:
    """Fuse dense and BM25 rankings using weighted Reciprocal Rank Fusion."""
    fused: dict[Any, dict[str, Any]] = {}
    for method, results, weight in (
        ("dense", dense_results, dense_weight),
        ("keyword", keyword_results, keyword_weight),
    ):
        seen_ids = set()
        for rank, result in enumerate(results, start=1):
            chunk_id = result["id"]
            if chunk_id in seen_ids:
                raise ValueError(f"Duplicate chunk ID {chunk_id!r} in {method} results.")
            seen_ids.add(chunk_id)

            entry = fused.setdefault(
                chunk_id,
                {
                    "id": chunk_id,
                    "content": result["content"],
                    "document_id": result.get("document_id"),
                    "prakas_no": result.get("prakas_no"),
                    "page_number": result.get("page_number"),
                    "source_url": result.get("source_url"),
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "keyword_rank": None,
                },
            )
            entry["rrf_score"] += weight / (k + rank)
            entry[f"{method}_rank"] = rank

    ranked = sorted(
        fused.values(),
        key=lambda item: (
            -item["rrf_score"],
            min(
                rank
                for rank in (item["dense_rank"], item["keyword_rank"])
                if rank is not None
            ),
            str(item["id"]),
        ),
    )
    return ranked[:top_k]


def search(*, query: str, top_k: int, connection, for_answer=False) -> list[dict[str, Any]]:
    """Entrypoint called by app.services.retrieval via HYBRID_ENTRYPOINT."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")
    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    candidates = max(CANDIDATES, int(top_k))
    ef_search = max(HNSW_EF_SEARCH, candidates)

    register_vector(connection)
    connection.execute(
        sql.SQL("SET LOCAL hnsw.ef_search = {}").format(sql.Literal(ef_search))
    )

    n_chunks, avg_chunk_length, db_dim = _get_corpus_stats(connection)
    query_vector = embed_query(query, expected_dim=db_dim)

    dense_results = dense_search(query_vector, limit=candidates, connection=connection)
    if not dense_results:
        return []

    dense_candidate_ids = {result["id"] for result in dense_results}
    keyword_results = keyword_search(
        query,
        limit=candidates,
        connection=connection,
        n_chunks=n_chunks,
        avg_chunk_length=avg_chunk_length,
    )
    keyword_results = [
        result for result in keyword_results if result["id"] in dense_candidate_ids
    ]
    fused = rrf_fuse(dense_results, keyword_results, k=RRF_K, top_k=int(top_k))
    if for_answer:
        from .evidence import enrich

        fused = enrich(query, fused, connection)

    output: list[dict[str, Any]] = []
    for rank, item in enumerate(fused, start=1):
        source_filename, source_url = _split_source(item.get("source_url"))
        page_number = item.get("page_number")
        if source_url and page_number is not None and "#" not in source_url:
            page_value = str(page_number)
            if page_value.isdecimal() and int(page_value) > 0:
                source_url = f"{source_url}#page={page_value}"
        prakas_no = item.get("prakas_no")
        if isinstance(prakas_no, str) and not prakas_no.strip():
            prakas_no = None

        record: dict[str, Any] = {
            "rank": rank,
            "chunk_id": item["id"],
            "chunk_text": item["content"],
            "document_id": item.get("document_id"),
            "prakas_no": prakas_no,
            "page_number": page_number,
            "source_filename": source_filename,
            "source_url": source_url,
            "rrf_score": item.get("rrf_score"),
            "document_title": item.get("document_title"),
        }
        output.append(record)
    return output
