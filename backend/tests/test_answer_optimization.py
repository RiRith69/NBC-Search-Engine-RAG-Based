import json
from unittest.mock import Mock

import pytest

from app.compare_answers import compare, word_count
from app.services.evidence import enrich
from app.services.gemini import EvidenceMismatch, GeminiAnswer, _resolve_quote


def candidate(key, text, source="rules.pdf", page=1):
    return {"id": key, "source_url": source, "content": text, "page_number": page}


def test_definition_can_outrank_an_incidental_reference():
    original = [candidate("a", "Trading book reporting template")]
    database = Mock()
    database.execute.return_value = [
        candidate("b", "Article 3. Trading book refers to records of instruments."),
        candidate("c", "Unrelated definitions."),
    ]
    rows = enrich("What does the trading book include?", original, database)
    assert [r["id"] for r in rows] == ["b"]
    assert database.execute.call_args.args[1] == (["rules.pdf"],)
    assert original[0]["id"] == "a"


def test_reviewed_corrections_need_source_page_and_content():
    pdf = "B7_024_745_PROKOR_Prakas_on_capital_adequacy_ratios_in_Deposit_taking_Eng.pdf"
    text = "Prakas 4.OAL | article 3. required minimum cars 8%"
    hit = candidate("NBC062_p2_c5", text, pdf, 2)
    database = Mock()
    fixed = enrich("capital", [hit], database)[0]
    assert fixed["prakas_no"] == "B7-024-745 Prokor"
    assert "15%" in fixed["content"] and "11%" in fixed["content"]
    for change in [{"source_url": "unrelated.pdf"}, {"page_number": 1},
                   {"content": "new extraction"}, {"id": "another"}]:
        assert "15%" not in enrich("capital", [hit | change], database)[0]["content"]
    assert hit["content"] == text
    database.execute.assert_not_called()


def test_minimum_question_recovers_reviewed_title_outside_fused_results():
    pdf = "B7_024_745_PROKOR_Prakas_on_capital_adequacy_ratios_in_Deposit_taking_Eng.pdf"
    database = Mock()
    database.execute.return_value = [
        candidate("NBC062_p2_c5", "article 3. required minimum cars 8%", pdf, 2),
    ]
    first = candidate("buffer", "An associated buffer.", "buffer.pdf")
    result = enrich("What is the minimum capital adequacy ratio for banks?", [first], database)
    assert pdf in database.execute.call_args.args[1][0]
    assert result[0]["id"] == "NBC062_p2_c5"
    assert "Total Capital Ratio 15%" in result[0]["content"]


@pytest.mark.parametrize(("question", "clause"), [
    ("What is the minimum liquidity coverage ratio required for banks?", "LCR of at least 87%"),
    ("What is the minimum LCR?", "liquidity coverage ratio shall be no less than 92.5 percent"),
    ("Minimum liquidity coverage ratio (LCR)?", "LCR must be not less than 90%"),
])
def test_minimum_ratio_recovers_operative_clause_with_one_slot(question, clause):
    pdf = "5759prakas-liquidity-coverage-ratio-english.pdf"
    database = Mock()
    database.execute.return_value = [
        candidate("title", "Prakas on Liquidity Coverage Ratio", pdf),
        candidate("weight", "LCR calculation uses collateral of at least 50%.", pdf),
        candidate("rule", f"Article 4. {clause}.", pdf, 2),
    ]
    original = [candidate("other", "Liquidity ratio for other institutions.")]
    rows = enrich(question, original, database)
    assert pdf in database.execute.call_args.args[1][0]
    assert [row["id"] for row in rows] == ["rule"]
    assert rows[0]["page_number"] == 2
    assert clause in rows[0]["content"]


def test_other_percentages_do_not_displace_liquidity_ratio_evidence():
    pdf = "5759prakas-liquidity-coverage-ratio-english.pdf"
    database = Mock()
    database.execute.return_value = [
        candidate("other", "Capital adequacy ratio of at least 15%.", pdf),
        candidate("weight", "LCR calculation uses a weight of at least 50%.", pdf),
        candidate("no_unit", "LCR of at least 3 days.", pdf),
    ]
    rows = enrich("What is the minimum LCR?", [candidate("a", "LCR reporting.")], database)
    assert [row["id"] for row in rows] == ["a"]


def test_no_subject_or_no_source_preserves_ranking():
    database = Mock()
    hits = [candidate("a", "First"), candidate("b", "Second")]
    assert enrich("What is the regulation?", hits, database) == hits
    assert enrich("Which regulation covers reserves?", [], database) == []
    database.execute.assert_not_called()


def test_ocr_prefix_cannot_be_confused_with_a_verified_identifier():
    hit = candidate("a", "Prakas A4.O2H | Article 4. Definitions", "2024_04_12_PrakasonMarketRisk_Eng.pdf")
    hit["prakas_no"] = "A4.O2H"
    checked = enrich("market risk", [hit], Mock())[0]
    assert checked["prakas_no"] == "B7-024-299 Prokor"
    assert checked["content"] == "Article 4. Definitions"
    other = enrich("market risk", [hit | {"source_url": "other.pdf"}], Mock())[0]
    assert other["prakas_no"] is None and "A4.O2H" not in other["content"]


def test_long_structured_response_accepts_more_than_five_cited_parts():
    parts = [
        {"section": "Explanation", "text": f"Statement {i}", "source_rank": 1, "quote": "evidence"}
        for i in range(7)
    ]
    assert len(GeminiAnswer.model_validate_json(json.dumps({"claims": parts})).claims) == 7


def test_citation_anchors_resolve_in_order_in_one_passage():
    source = "All banks in scope shall report monthly unless otherwise explicitly exempted."
    left = "all banks in scope"
    right = "unless otherwise explicitly exempted."
    assert _resolve_quote(f"{left} [...] {right}", source) == source
    for quote in [
        f"{right} [...] {left}", f"all banks [...] {right}", f"{left} [...] unknown end of passage"
    ]:
        with pytest.raises(EvidenceMismatch):
            _resolve_quote(quote, source)
    with pytest.raises(EvidenceMismatch):
        _resolve_quote(f"{left} [...] {right}", source + source)


def test_comparison_rejects_changed_labels_and_counts_only_answer_text():
    row = {"case": "a", "query": "question", "relevant": ["a"],
           "claims": [{"text": "**Capital** ratio 15%", "quote": "ignored"}]}
    assert word_count(row) == 3
    report = {"split": "test", "k": 5, "model": "m", "embedding_model": "e"}
    with pytest.raises(ValueError, match="label mismatch"):
        compare((report | {"after": {"rows": [row]}}, {}),
                (report | {"after": {"rows": [row | {"relevant": []}]}}, {}))
