from unittest.mock import MagicMock

import numpy as np

from app.services import hybrid


def test_dense_search_applies_cosine_distance_cutoff():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []
    vector = np.zeros(1024, dtype=np.float32)

    assert hybrid.dense_search(vector, limit=7, connection=connection) == []

    params = cursor.execute.call_args.args[1]
    assert params[2] == hybrid.DENSE_MAX_COSINE_DISTANCE
    assert params[-1] == 7


def test_stored_pdf_filename_maps_to_public_pdf():
    filename, source_url = hybrid._split_source("43.pdf")

    assert filename == "43.pdf"
    assert source_url == (
        "https://www.nbc.gov.kh/files/legislation/prakas/latest/en/43.pdf"
    )


def test_legacy_pdf_url_is_rewritten_and_keeps_page():
    filename, source_url = hybrid._split_source(
        "https://web.nbc.gov.kh/download_files/legislation/prakas_eng/44.pdf#page=8"
    )

    assert filename == "44.pdf"
    assert source_url == (
        "https://www.nbc.gov.kh/files/legislation/prakas/latest/en/44.pdf#page=8"
    )


def test_model_warmup_runs_an_encode(monkeypatch):
    embedder = MagicMock()
    monkeypatch.setattr(hybrid, "_get_embedder", lambda: embedder)

    hybrid.warmup()

    embedder.encode.assert_called_once_with(
        ["warmup"], normalize_embeddings=True, convert_to_numpy=True
    )


def test_keyword_results_are_limited_to_dense_qualified_chunks(monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(hybrid, "register_vector", lambda _: None)
    monkeypatch.setattr(hybrid, "_get_corpus_stats", lambda _: (10, 20.0, 1024))
    monkeypatch.setattr(hybrid, "embed_query", lambda *_args, **_kwargs: np.zeros(1024))
    monkeypatch.setattr(
        hybrid,
        "dense_search",
        lambda _vector, **_: [
            {
                "id": "NBC043-p3-a",
                "content": "Relevant passage",
                "document_id": "NBC043",
                "page_number": 3,
                "source_url": "43.pdf",
            }
        ],
    )
    monkeypatch.setattr(
        hybrid,
        "keyword_search",
        lambda _query, **_: [
            {"id": "NBC043-p3-a", "content": "Relevant passage"},
            {"id": "unrelated", "content": "Weak lexical match"},
        ],
    )

    results = hybrid.search(query="loan classification", top_k=5, connection=connection)

    assert [item["chunk_id"] for item in results] == ["NBC043-p3-a"]
    assert results[0]["source_filename"] == "43.pdf"
    assert results[0]["source_url"].endswith("43.pdf#page=3")


def test_no_dense_match_skips_keyword_only_results(monkeypatch):
    connection = MagicMock()
    keyword_search = MagicMock(return_value=[{"id": "weak", "content": "Weak match"}])
    monkeypatch.setattr(hybrid, "register_vector", lambda _: None)
    monkeypatch.setattr(hybrid, "_get_corpus_stats", lambda _: (10, 20.0, 1024))
    monkeypatch.setattr(hybrid, "embed_query", lambda *_args, **_kwargs: np.zeros(1024))
    monkeypatch.setattr(hybrid, "dense_search", lambda _vector, **_: [])
    monkeypatch.setattr(hybrid, "keyword_search", keyword_search)

    assert hybrid.search(query="hello", top_k=5, connection=connection) == []
    keyword_search.assert_not_called()
