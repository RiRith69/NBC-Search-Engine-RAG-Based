"""Keyword collections and the boundary to a reviewed existing hybrid function."""

import json
from collections.abc import Mapping
from importlib import import_module
from pathlib import Path

from ..core.config import BACKEND, Settings
from ..database.connection import Unavailable, read_only, vector_enabled
from ..schemas import Health, Passage, Result, SearchRequest, SearchResponse
from .bm25 import build_index, rank_bm25

NON_SEARCH_INPUTS = {
    "hello",
    "hi",
    "hey",
    "hiya",
    "good morning",
    "good afternoon",
    "good evening",
    "how are you",
    "thanks",
    "thank you",
}


def _is_greeting_only(query: str) -> bool:
    normalized = " ".join(query.casefold().split()).strip(" \t\r\n.,!?;:")
    return normalized in NON_SEARCH_INPUTS


class KeywordCollection:
    def __init__(self, path: Path):
        records = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(records, list) or not records:
            raise ValueError("A nonempty list of original passages is required.")
        self.sources = {}
        raw_docs = {}
        for i, item in enumerate(records):
            source = Passage.model_validate(item)
            # Numeric slots exist only in the in-memory index. They never become citations.
            tokens = item.get("tokens", source.chunk_text.split())
            if not isinstance(tokens, list) or not all(
                isinstance(t, str) for t in tokens
            ):
                raise ValueError("Invalid token list.")
            self.sources[i] = source.model_copy(update={"rrf_score": None})
            raw_docs[i] = {"pages": [(source.page_number, tokens)]}
        self.index = build_index(raw_docs)
        if not self.index["avgdl"]:
            raise ValueError("No searchable tokens in collection.")

    def search(self, request: SearchRequest) -> list[Result]:
        ranked = rank_bm25(request.query, self.index, top_k=request.top_k)
        return [
            Result(rank=n, **self.sources[key].model_dump())
            for n, (key, _, _) in enumerate(ranked, 1)
        ]


class RetrievalService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.collection = None
        self.hybrid = None
        self.hybrid_warmup = None
        try:
            if settings.search_mode == "sample":
                self.collection = KeywordCollection(
                    BACKEND.parent / "sample" / "excerpts.json"
                )
            elif settings.search_mode == "local" and settings.corpus_path:
                self.collection = KeywordCollection(BACKEND / settings.corpus_path)
            elif settings.search_mode == "hybrid" and settings.hybrid_entrypoint:
                module, function = settings.hybrid_entrypoint.split(":")
                adapter = import_module(module)
                entry = getattr(adapter, function)
                if callable(entry):
                    self.hybrid = entry
                warmup = getattr(adapter, "warmup", None)
                if callable(warmup):
                    self.hybrid_warmup = warmup
        except Exception:
            # Keep /health available for configuration diagnostics. Never load a fallback.
            self.collection = None
            self.hybrid = None
            self.hybrid_warmup = None

    def warmup(self) -> None:
        if self.hybrid_warmup is not None:
            self.hybrid_warmup()

    def health(self) -> Health:
        mode = self.settings.search_mode
        if mode != "hybrid":
            return Health(
                mode=mode,
                database="not_used",
                pgvector=None,
                search_available=self.collection is not None,
                indexed_passages=len(self.collection.sources) if self.collection else 0,
            )
        if not self.settings.database_url:
            return Health(
                mode=mode,
                database="unconfigured",
                pgvector=None,
                search_available=False,
            )
        try:
            with read_only(self.settings) as conn:
                vector = vector_enabled(conn)
            return Health(
                mode=mode,
                database="connected",
                pgvector=vector,
                search_available=vector and self.hybrid is not None,
            )
        except Exception:
            return Health(
                mode=mode, database="unavailable", pgvector=None, search_available=False
            )

    def search(self, request: SearchRequest) -> SearchResponse:
        if _is_greeting_only(request.query):
            hits = []
        elif self.collection is not None:
            hits = self.collection.search(request)
        elif self.settings.search_mode == "hybrid" and self.hybrid:
            with read_only(self.settings) as conn:
                if not vector_enabled(conn):
                    raise Unavailable()
                # The existing implementation owns embedding, candidate selection, fusion and limits.
                rows = self.hybrid(
                    query=request.query, top_k=request.top_k, connection=conn
                )
                hits = []
                for position, row in enumerate(rows, start=1):
                    if not isinstance(row, Mapping) or position > request.top_k:
                        raise ValueError("Unexpected retrieval contract.")
                    result = Result.model_validate({"rank": position, **row})
                    if hits and result.rank <= hits[-1].rank:
                        raise ValueError("Results must arrive in rank order.")
                    hits.append(result)
        else:
            raise Unavailable()
        return SearchResponse(
            query=request.query,
            mode=self.settings.search_mode,
            results=hits,
            total_results=len(hits),
        )
