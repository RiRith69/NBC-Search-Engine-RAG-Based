import pytest

from app.evaluate import Case, evaluate, metrics
from app.core.config import Settings
from app.schemas import Result
from app.services.context import prepare_context
from app.services.relevance import select_evidence
from app.services.retrieval import RetrievalService


def hit(rank, text, **kwargs):
    return Result(rank=rank, chunk_id=rank, chunk_text=text, **kwargs)


@pytest.mark.parametrize(
    "topic,passage",
    [
        ("what is the lcr", "Liquidity Coverage Ratio"),
        ("capital adequacy ratio", "The CAR applies to these institutions."),
        ("what is khqr", "Merchants accept KH QR."),
        ("reserve requirements", "Minimum reserves for deposits"),
        ("loans", "Loan classification"),
        ("what is monetary policy", "Monetary policies"),
        ("nbc", "National Bank of Cambodia"),
    ],
)
def test_variants_can_match_low_scoring_text(topic, passage):
    result = hit(3, passage, rrf_score=0.001)
    assert select_evidence(topic, [result]) == [result]


@pytest.mark.parametrize(
    "topic",
    [
        "zyxwvutsrqp", "who wrote hamlet", "student loan forgiveness",
        "what is the bakong app", "how does khqr work", "what is photosynthesis",
    ],
)
def test_generic_overlap_and_high_rrf_are_insufficient(topic):
    result = hit(1, "A bank loan application system in Cambodia", rrf_score=0.0327)
    assert select_evidence(topic, [result]) == []


def test_coverage_is_per_passage_and_counts_distinct_terms():
    hits = [hit(1, "Credit card."), hit(2, "Airline miles.")]
    assert not select_evidence("do credit cards earn airline miles", hits)
    assert select_evidence("credit credit card airline miles", hits) == hits
    assert not select_evidence("how does it work", hits)


def test_context_preserves_citations_and_verbatim_spacing():
    evidence = [
        hit(2, "First\n passage."),
        hit(4, " first PASSAGE. "),
        hit(5, "Next passage."),
    ]
    ctx = prepare_context(evidence)
    assert ctx.source_ranks == [2, 5]
    assert ctx.text == "[2] First\n passage.\n\n[5] Next passage."
    assert evidence[1].rank == 4


def test_context_budget_includes_headers_and_separators():
    evidence = [hit(1, "a" * 80), hit(2, "OK"), hit(3, "Yes")]
    assert prepare_context(evidence, max_chars=15).text == "[2] OK\n\n[3] Yes"
    assert prepare_context(evidence, max_chars=14).source_ranks == [2]
    assert prepare_context(evidence, max_chars=5) is None
    assert prepare_context([]) is None
    with pytest.raises(ValueError):
        prepare_context(evidence, max_chars=0)


def test_metrics_count_unique_hits_and_report_unanswerable_separately():
    rows = [
        ({"a", "b"}, ["x", "a", "a"]),
        ({"c"}, []),
        (set(), ["unrelated"]),
        (set(), []),
    ]
    assert metrics(rows, 3) == {
        "answerable": 2, "hits": 1, "precision@3": 0.1667,
        "recall@3": 0.25, "MRR@3": 0.25,
        "unanswerable": 2, "false_matches": 1,
    }


def test_sample_evaluation_comparison():
    service = RetrievalService(Settings(_env_file=None, search_mode="sample"))
    report = evaluate(service, [
        Case(query="Loan classification", relevant={"43.pdf"}),
        Case(query="Student loan forgiveness", relevant=set()),
    ], k=1)
    assert report["raw"]["false_matches"] == 1
    assert report["checked"]["false_matches"] == 0
    assert report["context"]["hits"] == 1
    assert report["failures"] == []
