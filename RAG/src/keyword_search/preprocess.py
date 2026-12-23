import re
from nltk.stem import PorterStemmer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
import sys
USE_STOPWORDS = True
USE_STEMMING = True
_stem = PorterStemmer().stem

def preprocess(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if USE_STOPWORDS:
        tokens = [t for t in tokens if t not in ENGLISH_STOP_WORDS]
    if USE_STEMMING:
        tokens = [_stem(t) for t in tokens]
    return tokens