"""Offline comparison of two reviewed Gemini benchmark runs."""

import argparse
import csv
import json
import re
from pathlib import Path
from statistics import mean

from .benchmark_answers import answer_scores, reviewed_scores


def word_count(row):
    return sum(len(re.findall(r"\b[\w]+(?:[.-]\w+)*\b", c["text"])) for c in row["claims"])


def load_run(directory):
    report = json.loads((directory / "test.json").read_text(encoding="utf-8"))
    review = json.loads((directory / "review.json").read_text(encoding="utf-8"))
    return report, review


def compare(baseline, optimized):
    runs = [baseline, optimized]
    for field in ("split", "k", "embedding_model", "model"):
        if baseline[0][field] != optimized[0][field]:
            raise ValueError(f"Different {field} in the two runs.")
    indexes = []
    for report, _ in runs:
        rows = report["after"]["rows"]
        index = {r["case"]: r for r in rows}
        if not rows or len(index) != len(rows):
            raise ValueError("Missing or duplicate cases.")
        indexes.append(index)
    old, new = indexes
    if old.keys() != new.keys() or any(
        old[k]["query"] != new[k]["query"] or old[k]["relevant"] != new[k]["relevant"]
        for k in old
    ):
        raise ValueError("Question or label mismatch.")
    common = [k for k in old if old[k]["claims"] and new[k]["claims"]]
    summary = {"paired_answer_count": len(common)}
    comparison = {k: {"case": k, "question": old[k]["query"]} for k in sorted(old)}
    for label, (report, review), index in zip(("baseline", "optimized"), runs, indexes):
        stage = report["after"]
        answers = [word_count(r) for r in index.values() if r["claims"]]
        summary[label] = {
            **answer_scores(list(index.values())), **reviewed_scores(report, review),
            "mean_words": mean(answers) if answers else None,
            "paired_mean_words": mean(word_count(index[k]) for k in common) if common else None,
            "attempts": sum(r.get("attempts", int("provider_ms" in r)) for r in index.values()),
            "reported_tokens": report["tokens"].get("totalTokenCount"),
            "http_ms": stage["ms"]["http"],
            "context": stage["quality"]["context"],
            "process_cpu_pct": stage["resources"]["process_cpu_pct"],
            "cpu_seconds": stage["resources"]["cpu_s"],
            "rss_mib": stage["resources"]["samples"].get("process_rss_mib"),
            "db_bytes": stage["storage"]["database_bytes"],
        }
        for key, row in index.items():
            judgment = review["judgments"].get(key)
            fields = {
                "status": row["status"], "ms": round(row["ms"]["http"], 1),
                "words": word_count(row), "claims": len(row["claims"]),
                "supported": sum(judgment["supported"]) if judgment else "",
                "core_correct": judgment["core_correct"] if judgment else "",
            }
            comparison[key].update({f"{label}_{k}": v for k, v in fields.items()})
    return summary, list(comparison.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("optimized", type=Path)
    args = parser.parse_args()
    summary, rows = compare(load_run(args.baseline), load_run(args.optimized))
    with (args.optimized / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    output = json.dumps(summary, indent=2)
    (args.optimized / "comparison.json").write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
