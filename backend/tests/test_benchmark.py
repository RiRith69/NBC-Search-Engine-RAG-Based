import pytest

from app.benchmark import distribution, quality
from app.benchmark_answers import answer_scores, reviewed_scores
from app.evaluate import Case


def test_nearest_rank_and_absent_stage():
    assert distribution([]) == {"n": 0}
    assert distribution(reversed(range(1, 21))) == {
        "n": 20, "mean": 10.5, "p50": 10, "p95": 19, "max": 20,
    }
    assert distribution([3])["p95"] == 3


def test_answer_scores_distinguish_abstention_from_failure():
    claim = {"labeled_hit": True, "quote_matches": True, "url": "https://nbc.gov.kh/"}
    rows = [
        {"case": "a", "claims": [claim, {**claim, "labeled_hit": False}],
         "relevant": ["abc"], "status": "answered"},
        {"case": "b", "claims": [], "relevant": ["def"], "status": "no_results"},
        {"case": "c", "claims": [], "relevant": [], "status": "insufficient_evidence"},
        {"case": "d", "claims": [], "relevant": [], "status": "unavailable"},
    ]
    scores = answer_scores(rows)
    assert scores["correct_abstention"] == scores["answerable_coverage"] == 0.5
    assert scores["quote_match_rate"] == 1 and scores["labeled_citation_rate"] == 0.5
    assert scores["unavailable"] == 1
    report = {"utc": "run", "after": {"rows": rows}}
    verdict = {"supported": [True, False], "core_correct": True, "on_topic": True}
    review = {"utc": "run", "judgments": {"a": verdict}}
    assert reviewed_scores(report, review) == {
        "core_correctness": 0.5, "answer_relevance": 1,
        "faithfulness": 0.5, "unsupported_claim_rate": 0.5,
    }
    with pytest.raises(ValueError, match="different run"):
        reviewed_scores(report, {**review, "utc": "other"})
    with pytest.raises(ValueError, match="every generated"):
        reviewed_scores(report, {**review, "judgments": {}})
    verdict["supported"] = [True]
    with pytest.raises(ValueError, match="each claim"):
        reviewed_scores(report, review)


def test_no_generated_answers_have_no_claim_score():
    scores = answer_scores([{"claims": [], "relevant": [], "status": "no_results"}])
    assert scores["quote_match_rate"] is None
    assert scores["correct_abstention"] == 1
    assert scores["answerable_coverage"] is None


def test_quality_separates_answerable_and_unsupported_queries():
    cases = {
        "a": Case(query="A", relevant={"a", "b"}),
        "b": Case(query="B", relevant={"c"}),
        "u": Case(query="U", relevant=set()),
    }
    records = {
        "a": {"raw": ["z", "b"], "checked": ["z", "b"], "context": ["b"]},
        "b": {"raw": ["x"], "checked": [], "context": []},
        "u": {"raw": ["x"], "checked": [], "context": []},
    }
    result = quality(cases, records)
    assert result["raw"]["hit_rate"] == 0.5
    assert result["raw"]["precision@5"] == 0.1
    assert result["raw"]["recall@5"] == 0.25
    assert result["raw"]["MRR@5"] == 0.25
    assert result["raw"]["rejection_rate"] == 0
    assert result["checked"]["rejection_rate"] == 1
    assert result["checked"]["missed_cases"] == ["b"]
    assert result["context"]["MRR@5"] == 0.5


def test_gpu_aggregates_processes_on_same_engine_only():
    pytest.importorskip("psutil")
    from app.benchmark_resources import busiest_engine

    assert busiest_engine({}) is None
    assert busiest_engine({
        "pid_123_luid_a_phys_0_eng_1_engtype_3D": 10,
        "pid_234_luid_a_phys_0_eng_1_engtype_3D": 15,
        "pid_345_luid_a_phys_0_eng_0_engtype_Copy": 20,
        "pid_123_luid_b_phys_0_eng_1_engtype_3D": 5,
    }) == 25
