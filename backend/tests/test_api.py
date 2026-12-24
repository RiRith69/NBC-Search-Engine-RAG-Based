import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.connection import Unavailable, read_only
from app.main import create_app
from app.schemas import Result, SearchResponse
from app.services import retrieval
from app.services.bm25 import preprocess


def client(mode="sample", **kwargs):
    defaults = {"database_url": None, "hybrid_entrypoint": "", "corpus_path": ""}
    return TestClient(
        create_app(Settings(_env_file=None, search_mode=mode, **(defaults | kwargs)))
    )


@pytest.fixture
def api():
    return client()


def test_health(api):
    data = api.get("/api/v1/health").json()
    assert data == dict(
        api="ok",
        mode="sample",
        database="not_used",
        pgvector=None,
        search_available=True,
        indexed_passages=4,
    )


@pytest.mark.parametrize(
    "query,filename,page",
    [
        (
            "What is the minimum liquidity coverage ratio required for banks?",
            "2017-Prakas-on-Liquidity-Risk-Management-Framework-for-BFIs.pdf",
            3,
        ),
        (
            "What are the capital adequacy requirements for commercial banks?",
            "2025_B37_025_536_Proko_Prakas_on_Capital_Buffer_in_Deposit_Taking.pdf",
            2,
        ),
        ("What are the regulations regarding loan classification?", "43.pdf", 3),
        (
            "What are the requirements for maintaining minimum reserve balances?",
            "44.pdf",
            2,
        ),
    ],
)
def test_real_sample(api, query, filename, page):
    res = api.post("/api/v1/search", json={"query": query, "top_k": 1})
    assert res.status_code == 200
    payload = res.json()
    assert payload["query"] == query and payload["total_results"] == 1
    record = payload["results"][0]
    assert record["rank"] == 1 and record["source_filename"] == filename
    assert record["source_url"].startswith(
        "https://www.nbc.gov.kh/files/legislation/prakas/latest/en/"
    )
    assert record["page_number"] == page and record["source_url"].endswith(
        f"#page={page}"
    )
    assert record.get("prakas_no") == (
        "B7.09-075 Prokor" if filename == "44.pdf" else None
    )
    assert not {
        "chunk_id",
        "rrf_score",
        "answer",
        "embedding",
    }.intersection(record)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"query": " "},
        {"query": ""},
        {"query": "a" * 2001},
        {"query": "risk", "top_k": 0},
        {"query": "risk", "top_k": 51},
        {"query": "risk", "top_k": True},
        {"query": "risk", "mode": "hybrid"},
        {"query": "risk", "include_context": "false"},
    ],
)
def test_validation(api, body):
    assert api.post("/api/v1/search", json=body).status_code == 422


def test_empty(api):
    r = api.post("/api/v1/search", json={"query": "zyxwvutsrqp"}).json()
    assert r["total_results"] == 0 and r["results"] == []
    assert r["intent"] == "search" and "couldn't find" in r["message"]


@pytest.mark.parametrize(
    "query,intent",
    [
        ("Hi", "greeting"),
        ("HELLO!!!", "greeting"),
        ("Hi hello", "greeting"),
        ("Good morning", "greeting"),
        ("  Good\t morning, HELLO!  ", "greeting"),
        ("What’s up?", "greeting"),
        ("Thank you", "gratitude"),
        ("Okay, thanks!", "gratitude"),
        ("Okay", "acknowledgment"),
        ("Goodbye", "farewell"),
        ("Good day!", "greeting"),
        ("Thanks so much.", "gratitude"),
        ("All right", "acknowledgment"),
        ("See you soon!", "farewell"),
        ("Thanks, bye!", "farewell"),
        ("Who is Messi?", "out_of_scope"),
        ("Hi, tell me about Lionel Messi!", "out_of_scope"),
        ("How to cook pizza?", "out_of_scope"),
        ("HOW do I bake a cake?", "out_of_scope"),
        ("What's the weather in Phnom Penh today?", "out_of_scope"),
        ("Please tell me a joke.", "out_of_scope"),
        ("What is the capital of France?", "out_of_scope"),
    ],
)
def test_non_search_skips_retrieval(api, query, intent):
    with patch.object(api.app.state.retrieval, "search") as search:
        response = api.post("/api/v1/search", json={"query": query})
        search.assert_not_called()

    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == intent and data["message"].strip()
    assert data["query"] == query and data["mode"] == "sample"
    assert data["total_results"] == 0 and data["results"] == []
    assert data["message"].isascii()


@pytest.mark.parametrize("query", ["", "  \t\n ", "?!", "\u200b", "👋"])
def test_blank_never_searches(api, query):
    with patch.object(api.app.state.retrieval, "search") as search:
        response = api.post("/api/v1/search", json={"query": query})
        search.assert_not_called()
    assert response.status_code == 422


@pytest.mark.parametrize(
    "query",
    [
        "What is Bakong?",
        "What is monetary policy?",
        "Hi, what is the National Bank of Cambodia?",
        "Hi, what is Bakong?",
        "Okay, what is KHQR?",
        "What is the rule for a café accepting KHQR?",
        "B7.09-075 Prokor",
        "Reserve requirements for KHR and USD",
        "Can I pay for pizza using Bakong?",
        "Who is Messi and does he promote NBC payments?",
        "How does the weather affect inflation?",
        "What is the capital of a commercial bank?",
        "Who is the governor?",
        "Unfamiliar topic",
    ],
)
def test_search_preserves_input_and_limit(api, query):
    service = api.app.state.retrieval
    with patch.object(service, "search", wraps=service.search) as search:
        response = api.post("/api/v1/search", json={"query": query, "top_k": 3})
        search.assert_called_once()
        request = search.call_args.args[0]
        assert request.query == query and request.top_k == 3
    assert response.status_code == 200
    assert response.json()["intent"] == "search"


def test_mixed_query_returns_cited_passage(api):
    query = "Hi, what is liquidity?"
    data = api.post("/api/v1/search", json={"query": query}).json()
    assert data["intent"] == "search" and "message" not in data
    assert data["query"] == query and data["total_results"] == 1
    assert data["results"][0]["source_url"].endswith(".pdf#page=3")
    assert "context" not in data


def test_opt_in_context_uses_unchanged_passages_and_original_ranks(api):
    query = "Hi, what is the minimum liquidity coverage ratio required for banks?"
    data = api.post(
        "/api/v1/search", json={"query": query, "include_context": True}
    ).json()
    assert data["intent"] == "search" and "message" not in data
    assert data["context"]["source_ranks"][0] == 1
    assert data["context"]["text"].startswith("[1] " + data["results"][0]["chunk_text"])
    assert data["results"][0]["source_url"].endswith(".pdf#page=3")


@pytest.mark.parametrize("query", ["Hi", "Thanks", "Who is Messi?", "zzzzzzz"])
def test_no_context_without_evidence(api, query):
    data = api.post(
        "/api/v1/search", json={"query": query, "include_context": True}
    ).json()
    assert data["message"] and not data["results"] and "context" not in data


def test_only_evidence_enters_context():
    api = client("hybrid")
    hits = [
        Result(rank=1, chunk_id="1", chunk_text="Unrelated.", rrf_score=0.032),
        Result(rank=2, chunk_id="2", chunk_text="Monetary policy.", rrf_score=0.015),
    ]
    query = "What is monetary policy?"
    raw = SearchResponse(query=query, mode="hybrid", results=hits, total_results=2)
    with patch.object(api.app.state.retrieval, "search", return_value=raw):
        data = api.post(
            "/api/v1/search", json={"query": query, "include_context": True}
        ).json()
    assert data["results"] == raw.model_dump(exclude_none=True)["results"]
    assert data["context"] == {"text": "[2] Monetary policy.", "source_ranks": [2]}


@pytest.mark.parametrize(
    "query",
    [
        "សួស្តី", "អរគុណ", "តើបាគងជាអ្វី?", "Hi, សួស្តី", "What is បាគង?",
        "你好", "مرحبا", "Привет", "Bonjour!", "¿Qué es Bakong?", "Hola",
        "Hi, comment fonctionne KHQR?",
    ],
)
def test_unsupported_language_returns_english_without_search(api, query):
    with patch.object(api.app.state.retrieval, "search") as search:
        response = api.post(
            "/api/v1/search", json={"query": query, "include_context": True}
        )
        search.assert_not_called()
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "unsupported_language"
    assert "English only" in data["message"] and data["message"].isascii()
    assert data["results"] == [] and data["total_results"] == 0
    assert "context" not in data


def test_greeting_works_even_without_collection():
    api = client("hybrid")
    data = api.post("/api/v1/search", json={"query": "hey"}).json()
    assert data["mode"] == "hybrid" and data["intent"] == "greeting"


@pytest.mark.parametrize(
    "query",
    ["What is Bakong?", "Hi, what is Bakong?", "How does Bakong work?", "KHQR", "What is the KH QR app?"],
)
def test_direct_product_lookup_without_named_evidence(query):
    api = client("hybrid")
    unrelated = Result(
        rank=1, chunk_id=1, chunk_text="Business day definitions", rrf_score=0.032
    )
    raw = SearchResponse(query=query, mode="hybrid", results=[unrelated], total_results=1)
    with patch.object(api.app.state.retrieval, "search", return_value=raw) as search:
        data = api.post("/api/v1/search", json={"query": query}).json()
        search.assert_called_once()
    assert data["intent"] == "search" and data["message"]
    assert data["results"] == [] and data["total_results"] == 0


@pytest.mark.parametrize(
    "query,title",
    [
        ("What is Bakong?", "Bakong"),
        ("What is KHQR?", "KHQR"),
        ("How do Bakong and bank transfers compare?", "Bank transfers"),
    ],
)
def test_named_or_broader_search_preserves_ranked_results(query, title):
    api = client("hybrid")
    hits = [
        Result(rank=1, chunk_id=1, chunk_text="Transfers", rrf_score=0.016),
        Result(rank=2, document_title=title, chunk_text="Payments", rrf_score=0.012),
    ]
    raw = SearchResponse(query=query, mode="hybrid", results=hits, total_results=2)
    with patch.object(api.app.state.retrieval, "search", return_value=raw):
        data = api.post("/api/v1/search", json={"query": query}).json()
    assert data == raw.model_dump(exclude_none=True)


def test_cleaning():
    assert preprocess("the Licences, licensing licence shall not") == [
        "licens",
        "licens",
        "licens",
        "shall",
        "not",
    ]


def test_local(tmp_path):
    path = tmp_path / "source.json"
    path.write_text(
        json.dumps(
            [
                {
                    "document_id": "doc",
                    "chunk_text": "  Exact text\nwith spacing. ",
                    "source_url": "javascript:alert(0)",
                    "rrf_score": 1,
                    "embedding": [1, 2],
                }
            ]
        )
    )
    local = client("local", corpus_path=str(path))
    result = local.post("/api/v1/search", json={"query": "spacing"}).json()
    assert result["results"] == [
        {"document_id": "doc", "chunk_text": "  Exact text\nwith spacing. ", "rank": 1}
    ]


@pytest.mark.parametrize("mode", ["hybrid", "local"])
def test_no_silent_fallback(mode):
    api = client(mode)
    assert not api.get("/api/v1/health").json()["search_available"]
    assert api.post("/api/v1/search", json={"query": "loans"}).status_code == 503


def test_db_failure(monkeypatch):
    def fail(*args, **kwargs):
        raise psycopg.OperationalError("private connection details")

    monkeypatch.setattr(psycopg, "connect", fail)
    api = client("hybrid", database_url="private", hybrid_entrypoint="math:sqrt")
    health = api.get("/api/v1/health")
    assert health.json()["database"] == "unavailable"
    r = api.post("/api/v1/search", json={"query": "capital"})
    assert r.status_code == 503
    assert "private" not in (health.text + r.text)


@pytest.mark.parametrize("state", ["off", "on"])
def test_read_only_guard(monkeypatch, state):
    cfg = Settings(_env_file=None, search_mode="hybrid", database_url="mock")
    conn = MagicMock()
    conn.execute.return_value.fetchone.return_value = {"transaction_read_only": state}
    connect = MagicMock()
    connect.return_value.__enter__.return_value = conn
    monkeypatch.setattr(psycopg, "connect", connect)
    if state == "off":
        with pytest.raises(Unavailable), read_only(cfg):
            pytest.fail("Writable session passed guard")
    else:
        with read_only(cfg) as checked:
            assert checked.read_only is True
    assert "default_transaction_read_only=on" in connect.call_args.kwargs["options"]


def test_hybrid_contract(monkeypatch):
    connection = object()

    @contextmanager
    def open_readonly(_):
        yield connection

    def existing(**kwargs):
        assert kwargs == dict(query="Original?", top_k=2, connection=connection)
        return [
            dict(
                document_id="TEST",
                chunk_id=0,
                document_title="Original Fixture",
                prakas_no="P",
                page_number=12,
                chunk_text="First",
                source_filename="test.pdf",
                rrf_score=0.013,
                embedding=[1],
                credentials="hidden",
            ),
            dict(chunk_id="B", chunk_text="Second", rrf_score=0.012),
        ]

    monkeypatch.setattr(retrieval, "read_only", open_readonly)
    monkeypatch.setattr(retrieval, "vector_enabled", lambda c: c is connection)
    monkeypatch.setattr(
        retrieval, "import_module", lambda mod: SimpleNamespace(run=existing)
    )
    api = client("hybrid", database_url="mock", hybrid_entrypoint="test:run")
    assert api.get("/api/v1/health").json()["pgvector"]
    r = api.post("/api/v1/search", json={"query": "Original?", "top_k": 2})
    assert r.status_code == 200 and "hidden" not in r.text and "embedding" not in r.text
    assert r.json()["results"] == [
        dict(
            rank=1,
            document_id="TEST",
            chunk_id=0,
            document_title="Original Fixture",
            prakas_no="P",
            page_number=12,
            chunk_text="First",
            source_filename="test.pdf",
            rrf_score=0.013,
        ),
        dict(rank=2, chunk_id="B", chunk_text="Second", rrf_score=0.012),
    ]
    monkeypatch.setattr(retrieval, "vector_enabled", lambda _: False)
    assert api.post("/api/v1/search", json={"query": "Original?"}).status_code == 503


def test_hybrid_adapter_warms_during_app_startup(monkeypatch):
    warmup = MagicMock()
    monkeypatch.setattr(
        retrieval,
        "import_module",
        lambda _: SimpleNamespace(run=lambda **_: [], warmup=warmup),
    )
    app = create_app(
        Settings(
            _env_file=None,
            search_mode="hybrid",
            database_url=None,
            hybrid_entrypoint="test:run",
        )
    )

    with TestClient(app):
        pass

    warmup.assert_called_once_with()


def test_cors(api):
    for origin, allowed in [
        ("http://localhost:3000", True),
        ("https://example.org", False),
    ]:
        req = api.options(
            "/api/v1/search",
            headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
        )
        assert (req.headers.get("access-control-allow-origin") == origin) == allowed
    with pytest.raises(ValueError):
        client(cors_origins="*")


def test_compare_checks_order_and_metadata():
    from app.compare import compare

    hit = Result(rank=1, document_id="test", chunk_text="verbatim", rrf_score=0.021)
    response = SearchResponse(
        mode="hybrid", query="test", results=[hit], total_results=1
    )
    compare([hit], response)
    with pytest.raises(ValueError):
        compare([hit], response.model_copy(update={"mode": "sample"}))
    with pytest.raises(ValueError):
        compare([hit.model_copy(update={"rrf_score": 0.02})], response)
