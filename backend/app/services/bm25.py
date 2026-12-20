"""Extracted from NBC_BM25_v2 cells 4, 9, 10 and 12 (zero-based).
Only the data and index globals became arguments. No notebook cells execute at runtime.
"""

import math
from collections import Counter, defaultdict
from functools import lru_cache

from nltk.stem import PorterStemmer

STOP_WORDS = set(
    """a an the is are was were be been being of to in on at for with and or
this that these those it its as by from into over under about than then so if but will
has have had can would which any all""".split()
)

SPELLING = {
    "licence": "license",
    "licences": "licenses",
    "licenced": "licensed",
}  # UK -> US
_stemmer = PorterStemmer()


@lru_cache(maxsize=None)
def stem_word(w):
    return _stemmer.stem(w)


def clean_tokens(tokens, stem=True, stopwords=True):
    """Strip edge punctuation, lowercase, drop 1-letter junk and very long OCR garbage,
    optionally drop stop words and stem."""
    out = []
    for t in tokens:
        t = t.lower().strip(".,;:'\"()[]")
        if len(t) < 2 or len(t) > 20:
            continue
        if stopwords and t in STOP_WORDS:
            continue
        t = SPELLING.get(t, t)
        if stem and t.isalpha():
            t = stem_word(t)
        out.append(t)
    return out


def preprocess(text, stem=True, stopwords=True):
    """Query goes through the SAME cleaning as the corpus."""
    return clean_tokens(text.lower().split(), stem, stopwords)


def build_index(raw_docs, level="file", stem=True, stopwords=True):
    units, parent = {}, {}
    for doc_id, d in raw_docs.items():
        if level == "file":
            toks = [t for _, ts in d["pages"] for t in ts]
            units[doc_id], parent[doc_id] = clean_tokens(toks, stem, stopwords), doc_id
        else:
            for pn, ts in d["pages"]:
                toks = clean_tokens(ts, stem, stopwords)
                if toks:
                    uid = f"{doc_id}_p{pn}"
                    units[uid], parent[uid] = toks, doc_id
    tf_table = {u: Counter(t) for u, t in units.items()}
    postings = defaultdict(dict)
    for u, c in tf_table.items():
        for term, f in c.items():
            postings[term][u] = f
    doc_len = {u: len(t) for u, t in units.items()}
    N = len(units)
    return {
        "level": level,
        "stem": stem,
        "stopwords": stopwords,
        "tf": tf_table,
        "postings": postings,
        "len": doc_len,
        "N": N,
        "avgdl": sum(doc_len.values()) / N,
        "parent": parent,
    }


def tf(term, unit, idx):
    return idx["tf"][unit].get(term, 0)


def df(term, idx):
    return len(idx["postings"].get(term, {}))


def idf_bm25(term, idx):
    n = df(term, idx)
    return math.log((idx["N"] - n + 0.5) / (n + 0.5) + 1)


def bm25_score(q_terms, unit, idx, k1=1.5, b=0.75):
    """q_terms: a set of already-preprocessed query terms."""
    score = 0.0
    for term in q_terms:
        f = tf(term, unit, idx)
        if f == 0:
            continue
        score += (
            idf_bm25(term, idx)
            * (f * (k1 + 1))
            / (f + k1 * (1 - b + b * idx["len"][unit] / idx["avgdl"]))
        )
    return score


def rank_bm25(query_text, idx, top_k=10, k1=1.5, b=0.75):
    """Returns [(doc_id, score, best_unit)]. Only units that contain a query term are scored."""
    q_terms = set(preprocess(query_text, idx["stem"], idx["stopwords"]))
    candidates = set()
    for t in q_terms:
        candidates.update(idx["postings"].get(t, {}))
    best = {}  # keep the best unit per document
    for u in candidates:
        s = bm25_score(q_terms, u, idx, k1, b)
        d = idx["parent"][u]
        if s > 0 and (d not in best or s > best[d][0]):
            best[d] = (s, u)
    ranked = sorted(
        ((d, s, u) for d, (s, u) in best.items()), key=lambda x: x[1], reverse=True
    )
    return ranked[:top_k]
