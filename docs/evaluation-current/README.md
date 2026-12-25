# NBC Search Engine evaluation · 25 December 2026

[Two-page report](NBC-RAG-Evaluation.pdf) · [Excel workbook with individual cases and timings](NBC-RAG-Evaluation.xlsx)

The current answer path ranked the labeled passage first on all six answerable test questions. Five answers covered the main facts. The remaining answer failed verification. The benchmark assesses behavior on known questions used during development. An independent review of unseen questions is still needed to estimate accuracy in deployment.

## What ran

- [Retrieval run](retrieval/summary.json) and [timings](retrieval/timings.csv) cover 22 development, 12 validation and 12 test questions. The 46 questions ran three times with identical passage IDs. Quality counts each question once. All 25 separate social or off-topic controls bypassed retrieval, averaging 4.72 ms.
- [Paired run](test.json) used the same 12 test questions in the same shuffled order, first with generation off and then on. The answer path enables extra evidence selection before Gemini. It recovered the trading-book definition. The comparison includes both that selection step and generation.
- [Review](review.json) records a provisional AI assessment of the 11 returned paragraphs against the full cited passages. [Comparison CSV](comparison.csv) and [metrics](comparison.json) compare two Gemini runs. Here, baseline means the [previously saved optimized run](../optimized/README.md). Use the workbook's **Paired results** tab for retrieval alone versus Gemini in this run.
- [Separate LCR check](lcr-check.json) used the running local website API. The first five retrieval-only passages missed the labeled article. The answer path ranked it first and returned the matching percentage and page link. This check is excluded from all scores.

## Results

| Paired test | Retrieval only | Answer path |
| --- | ---: | ---: |
| Mean / median HTTP time | 0.339 / 0.314 s | 4.653 / 3.110 s |
| Nearest-rank P95 | 0.492 s | 23.356 s |
| Mean process CPU share | 38.26% | 5.29% |
| Process CPU seconds per request | 1.557 | 2.954 |
| Mean / peak sampled RSS | 1,980.7 / 1,981.9 MiB | 1,984.7 / 1,988.3 MiB |
| Database size | 23.47 MiB | 23.47 MiB |
| Precision@5 | 16.67% | 20.00% |
| Recall@5 and Hit@5 | 83.33% | 100% |
| MRR@5 | 0.8333 | 1.0000 |

The 12 paired requests include five quick no-results messages. Seven requests reached Gemini with nine attempts, including two retries. The five answerable questions that produced answers averaged 0.342 seconds without generation and 4.515 seconds with it. The single slowest request accounts for P95 because the test is small. The host averaged roughly 96% RAM use across all applications. CPU share fell during network waits even as local CPU seconds per request increased.

The broader retrieval-only run averaged 304 ms over 138 requests. Across the 24 answerable questions, context Precision@5 was 25.83%, Recall@5 was 93.75%, Hit@5 was 95.83% and MRR@5 was 0.8681. Relevance checking rejected 21 of 22 unsupported questions. The 12 paired cases are part of those 46, so the two sets cannot be added together.

## Error analysis

- **Capital buffer** returned `unavailable` after two provider attempts and failed verification despite the labeled passage ranking first. The application does not record which validation check ultimately failed. Count it as a missed answer.
- **Hotel discount** took 23.356 seconds. The response correctly explained that the text contained no discount rule. The API labeled it `answered`, so strict abstention was 5/6. No benefit was promised.
- **Support** was 9/11 paragraphs. The asset definition narrowed a condition. A trading-book paragraph included a timing rule supported by another passage. All 11 quotes matched and had source URLs. URL presence does not establish link availability, current legal status or complete support.

## Scoring and boundaries

For each answerable question, let H be the number of distinct labeled IDs among the first five prepared passages, R the number of labeled IDs, and r the position of the first matching passage. Average H/5, H/R, the indicator H > 0 and 1/r respectively for Precision@5, Recall@5, Hit@5 and MRR@5. Use zero reciprocal rank for misses. Each answerable test question has a single labeled passage, so 20% is the maximum measurable Precision@5 on this split. Other relevant passages may be unlabeled.

Core coverage counts answers with the main reference facts divided by all answerable cases, including failures. Paragraph support requires all material statements to follow from the paragraph's own cited passage and verified metadata. Strict abstention counts only `no_results` or `insufficient_evidence` on unsupported cases.

Each timer covers a local HTTP request including serialization. P95 uses sorted position ceil(0.95 × N), counting from one. CPU share is 100 × process CPU seconds / (elapsed seconds × 12 logical CPUs). RSS is sampled every 200 ms for the paired run and 500 ms for retrieval alone. Memory values use 1,048,576 bytes per MiB. The process includes the API, HTTP client and sampler. Browser rendering, startup, warmup, PostgreSQL process resources and cloud hardware are outside these measurements. PostgreSQL storage uses pg_database_size.

## Reproduction

Run from the project root in the configured Python environment. The first command scores the saved review offline. The final command uses Gemini quota for the public questions and selected passages. Use a fresh output directory for each new run and review its new paragraphs independently.

```powershell
Set-Location backend
python -m app.benchmark_answers --output ../docs/evaluation-current --review ../docs/evaluation-current/review.json
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m app.benchmark --repeats 3 --output private-data/new-evaluation/retrieval
python -m app.benchmark_answers --split test --output private-data/new-evaluation
```
