"""Check textual evidence after retrieval without changing the retriever's scores."""

import re

from ..schemas import Result
from .bm25 import STOP_WORDS, stem_word

# Question framing and common collection words carry little evidence on their own.
_FILLER = set("""
what when where who whom why how does do did could should might may me you my
your tell show explain give find please know want need help information regarding s
mean means definition define work works used use between more much many
i after before purpose basis compare
""".split())

_BACKGROUND = set("""
nbc national bank banks banking cambodia cambodian financial institution institutions
regulation regulations prakas document documents requirements requirement required
loan loans commercial
""".split())

# Recognize a few common NBC abbreviations even when a passage spells them out.
RATIO_ALIASES = {
    "liquidity coverage ratio": "lcr",
    "capital adequacy ratio": "car",
}
_ALIASES = {
    **RATIO_ALIASES,
    "national bank of cambodia": "nbc",
    "high quality liquid assets": "hqla",
    "kh qr": "khqr",
}


def _words(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.casefold())
    words = set(tokens)
    padded = " " + " ".join(tokens) + " "
    for phrase, abbreviation in _ALIASES.items():
        if f" {phrase} " in padded:
            words.add(abbreviation)
    return words


def _stems(words: set[str]) -> set[str]:
    return {stem_word(word) for word in words}


def _matches(hit: Result, terms: set[str]) -> bool:
    fields = (
        hit.chunk_text, hit.document_title, hit.source_filename, hit.prakas_no,
        hit.document_id, hit.chunk_id,
    )
    text = " ".join(str(value) for value in fields if value is not None)
    words = _words(text)
    # A short source may use just the acronym from the longer query.
    for phrase, abbreviation in _ALIASES.items():
        if abbreviation in words and abbreviation in terms:
            words.update(phrase.split())
    matched = terms & _stems(words)
    # Half retained all labeled development hits. Two thirds lost LCR evidence.
    return len(matched) / len(terms) >= 0.5


def select_evidence(topic: str, results: list[Result]) -> list[Result]:
    """Keep original ranks. A lexical match is a useful signal, not proof of an answer."""
    words = _words(topic) - STOP_WORDS - _FILLER
    # A product definition must name the product, even if "app" or "system" matches.
    products = words & {"bakong", "khqr"}
    if products and words - products <= {"app", "system", "kh", "qr"}:
        words = products
    terms = _stems((words - _BACKGROUND) or words)
    if not terms:
        return []
    return [hit for hit in results if _matches(hit, terms)]
