"""Read-only, document-aware evidence selection after hybrid fusion."""

import json
import re
from pathlib import Path

from .bm25 import STOP_WORDS
from .intent import normalize_text
from .relevance import RATIO_ALIASES

_REVIEWED = json.loads(Path(__file__).with_name("reviewed_sources.json").read_text("utf-8"))
_FRAMING = set("""
hi hello what does do how define defined means explain include includes contain
definition purpose tell me please according nbc cambodia bank banks banking financial
institutions regulatory regulation regulations prakas rules establishes establish
minimum required requirements requirement applies governing governs set sets
""".split())


def _review(item):
    """Apply only reviewed public PDF corrections. Never infer numbers from OCR."""
    record = _REVIEWED.get(item.get("source_url"))
    label, separator, body = item["content"].partition(" | ")
    if not record:
        # Generated OCR prefixes can contain broken identifiers. Keep the actual
        # article, but do not present an unreviewed prefix as an instrument number.
        if separator and body.strip() and label.casefold().startswith("prakas ") and item.get("prakas_no"):
            return {**item, "content": body, "prakas_no": None}
        return item
    content = body if separator and body.strip() else item["content"]
    correction = record["corrections"].get(item["id"])
    if (correction and str(item["page_number"]) == str(correction["page"])
            and content.casefold().startswith(correction["prefix"])):
        content = correction["text"]
    return {
        **item, "content": content, "prakas_no": record["prakas_no"],
        "document_title": record["document_title"],
    }


def _states_minimum(body, subject):
    # Tie the bound to the requested ratio. Other percentages in the same
    # regulation can be weights or runoff rates used in its calculation.
    abbreviation = RATIO_ALIASES.get(subject)
    if not abbreviation:
        return False
    return bool(re.search(
        rf"\b(?:{re.escape(subject)}|{abbreviation})\b\s+"
        r"(?:(?:of|is|shall be|must be)\s+)?(?:at least|no less than|not less than)\s+"
        r"\d+(?:\.\d+)?\s*(?:%|per\s*cent\b)",
        body, re.IGNORECASE,
    ))


def _priority(item, subject, identify, minimum):
    body = item["content"].split(" | ", 1)[-1]
    text = normalize_text(body)
    title = normalize_text(item.get("document_title") or item.get("source_url") or "")
    if identify and ("prakas on " + subject in title or title.startswith(subject)):
        # Bring the actual instrument and operative articles ahead of cross-references.
        if minimum and _states_minimum(body, subject):
            return 7
        if "required minimum" in text and "%" in item["content"]:
            return 7 if minimum else 4
        if "prakas on " + subject in text:
            return 6
        if "purpose" in text and subject in text:
            return 5
        if "formula" in text:
            return 3
        if "scope" in text or "signing date" in text:
            return 2
    if any(f" {subject} {verb} " in f" {text} " for verb in (
        "refers to", "means", "is defined as", "are defined as",
    )):
        return 1
    return 0


def enrich(query, fused, connection):
    """Look up supporting articles in retrieved sources and matching reviewed titles."""
    original = [_review(item) for item in fused]
    topic = normalize_text(query)
    identify = bool(re.search(r"\b(regulations?|prakas|requirements?|minimum|rules|governs)\b", topic))
    terms = [w for w in topic.split() if w not in STOP_WORDS and w not in _FRAMING]
    subject = " ".join(terms)
    for phrase, abbreviation in RATIO_ALIASES.items():
        if subject in (abbreviation, phrase + " " + abbreviation, phrase + "s"):
            subject = phrase
            break
    sources = list(dict.fromkeys(item["source_url"] for item in original if item.get("source_url")))
    if not sources or not subject or not (identify or re.search(r"\b(what|define|definition|explain)\b", topic)):
        return original

    # A related instrument can occupy every fusion slot. A multi-word match at
    # the start of a reviewed title can recover the primary instrument.
    for filename, record in _REVIEWED.items():
        title = normalize_text(record["document_title"])
        if " " in subject and title.startswith("prakas on " + subject):
            identify = True
            if filename not in sources:
                sources.append(filename)

    def priority(item):
        return _priority(item, subject, identify, "minimum" in topic.split())

    # Limit the extra lookup to definition and principal regulatory clauses.
    rows = connection.execute(
        """SELECT chunk_id AS id, content, document_id, prakas_no, page_number, source_url
           FROM chunks
           WHERE source_url = ANY(%s)
             AND content ~* '(definition|refers to|means |defined as|prakas on |purpose|scope|minimum|at least|less than|formula|signing date)'
           ORDER BY source_url, page_number, chunk_id""",
        (sources,),
    )
    seen = {item["id"] for item in original}
    candidates = original.copy()
    for row in rows:
        if row["id"] not in seen:
            item = _review(row)
            if priority(item):
                candidates.append(item)
                seen.add(item["id"])
    # Stable ties retain the original RRF order. Expanded rows have no fusion score.
    return sorted(candidates, key=priority, reverse=True)[:len(original)]
