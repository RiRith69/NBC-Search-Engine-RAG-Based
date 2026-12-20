"""Offline check of a notebook export against the local API. Prints no query or passage."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

from .schemas import Result, SearchRequest, SearchResponse

ENDPOINT = "http://127.0.0.1:8000/api/v1/search"


def compare(expected: list[Result], actual: SearchResponse) -> None:
    if actual.mode != "hybrid":
        raise ValueError("Wrong collection")
    if actual.total_results != len(expected) or len(expected) != len(actual.results):
        raise ValueError("Result count differs")
    for original, returned in zip(expected, actual.results, strict=True):
        if original != returned:
            raise ValueError("Different source fields, text, score or order")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Reviewed private JSON export")
    source = parser.parse_args().baseline
    cases = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(cases, list) or not cases:
        raise SystemExit("Provide at least one notebook result.")
    for number, case in enumerate(cases, 1):
        try:
            request = SearchRequest(query=case["query"], top_k=case["top_k"])
            expected = [Result.model_validate(r) for r in case["results"]]
            req = Request(
                ENDPOINT,
                data=request.model_dump_json().encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=90) as response:
                actual = SearchResponse.model_validate_json(response.read())
            if actual.query != request.query:
                raise ValueError("Different query")
            compare(expected, actual)
        except Exception:
            raise SystemExit(
                f"Case {number} failed. Check the API, mode and exact notebook export locally."
            ) from None
    print(f"Matched {len(cases)} hybrid search cases.")


if __name__ == "__main__":
    main()
