# NBC chatbot evaluation after answer improvements

The same five questions received answers in both Gemini runs. Their average length went from **76.4 to 155.2 words**. The revised answers covered the main requested facts in **five of six** answerable cases, up from three. One question about the capital buffer still failed verification. All six unsupported questions received no substantive answer.

[Per-question comparison in Excel-compatible CSV](comparison.csv) · [Computed metrics](comparison.json) · [Final answers and timings](test.json) · [Reviewer decisions](review.json) · [Original run](../post-llm/README.md)

## Interpretation

The assessment covers a small, previously inspected set of [12 English questions](../../backend/evaluation/hybrid_test.json), including six with one labeled passage each and six without supporting evidence. Treat this as a regression check. Changes were informed by earlier failures, so the scores cannot estimate performance on unseen questions. Codex reviewed the answers against the indexed passages. No independent banking specialist graded them. Current legal applicability was outside the review.

| Measure | Saved Gemini run | Revised Gemini run |
| --- | ---: | ---: |
| Answers returned for answerable questions | 5/6 | 5/6 |
| Essential facts covered, counting failures as misses | 3/6 (50%) | 5/6 (83.33%) |
| On-topic answers among returned answers | 5/5 | 5/5 |
| Fully supported answer units | 12/15 (80%) | 10/12 (83.33%) |
| Units missing support or qualifications | 3/15 | 2/12 |
| Quotes resolved to the cited context | 15/15 | 12/12 |
| Answerable questions with a labeled citation | 4/6 | 5/6 |
| Correct refusals on unsupported questions | 6/6 | 6/6 |
| Average words on the five matched answers | 76.4 | 155.2 |
| Prepared evidence Precision@5 | 16.67% | 20.00% |
| Prepared evidence Recall@5 and Hit@5 | 83.33% | 100% |
| Prepared evidence MRR@5 | 0.8333 | 1.0000 |

Four answers grew and one became shorter. Counting words excludes supporting quotes, source labels and headings. The unit of support is one cited answer object. A revised unit may contain several sentences. Every material assertion must be supported by the full cited passage or its verified title and number. Variation in unit size limits direct comparison of support rates. A correctly located quote cannot by itself establish that the interpretation is sound.

The reference judgment asks whether the main fact was present. A paragraph can convey the right classification yet weaken a condition. This happened in case 04. Per-question reasons are in [review.json](review.json). As there is only one positive label per answerable question, the maximum Precision@5 on these labels is 20%. Other cited articles may also be relevant.

## Speed, computing resources and usage

| Metric | Retrieval alone in final run | Saved Gemini run | Revised Gemini run |
| --- | ---: | ---: | ---: |
| Mean request time | 0.281 s | 4.498 s | 3.422 s |
| Median request time | 0.276 s | 2.540 s | 3.583 s |
| P95 request time | 0.339 s | 31.307 s | 9.910 s |
| Process CPU share | 45.27% | 6.12% | 6.68% |
| Mean process RAM (RSS) | 1,978.1 MiB | 1,965.8 MiB | 1,984.3 MiB |
| Peak sampled process RAM | 1,979.3 MiB | 1,980.8 MiB | 1,987.1 MiB |
| PostgreSQL database | 23.47 MiB | 23.47 MiB | 23.47 MiB |
| Gemini attempts including retries | 0 | 7 | 9 |
| Reported Gemini tokens | 0 | 6,807 | 17,779 |

The revised run spent **about one additional second at the median**. The saved run had a 31-second timeout, which raised its mean and P95. At this sample size P95 equals the slowest request. On the five matched successful questions the mean rose from 3.19 to 5.02 seconds. The last run reported 13,887 input and 3,892 output tokens. The previous timeout reported no usage. These figures exclude separate development experiments. A longer answer, a larger prompt and retries all consume quota.

Both Gemini runs used gemini-3.1-flash-lite, CPU BGE-M3, top five, 2,386 chunks and 77 document IDs. The saved run predates the changes. It was measured at a different time with different host load and provider conditions. Timings are descriptive. Each benchmark uses a warmed local FastAPI process, one serial loopback client and a 200 ms resource sampler. Model startup, the browser and Google's hardware are outside the measurement. PostgreSQL is a separate process. The CPU percentage is process CPU seconds divided by wall seconds and logical CPU count, multiplied by 100. The sample includes time waiting for a network response.

## What the cases revealed

- **Foreign currency and controls.** The responses preserved the guarantee conditions and included trading-day and close-of-business controls. The additional applicant rule was scoped to applicants.
- **Trading book.** The definition returned at rank one, replacing an incidental hit. This was the only change in selected IDs on the 12 questions. The new answer explains trading and hedging purposes. Some secondary explanations require reading beyond the model's short quotation on the same page.
- **Encumbrance and overdue loans.** An extra reporting example generalized beyond the cited scope. Another answer used “generally” for a mandatory requirement. Both paragraphs failed the strict support check.
- **Capital buffer.** Gemini returned HTTP 200 twice, but the application could not verify the output and withheld it. This is a failed answer. It receives no credit as a correct refusal.
- **Unsupported questions.** Five failed the evidence check. One had a lexical match and Gemini declined to answer. The relevance check by itself rejected five out of six in both runs.

## Capital-adequacy example

The [separate live response](capital.json) is excluded from the scores. The original question “Which NBC regulation establishes the requirements for bank capital adequacy?” returned four sections covering identification, scope, minimums and calculation. The source links point to pages 1 and 2. A minimum-ratio rephrasing also retrieved the table at rank one. The evaluated source material includes [reviewed corrections](../../backend/app/services/reviewed_sources.json) for the capital-adequacy document and the market-risk identifier. This is a limited correction set. The remaining OCR, document versions and page references require review.

## Implementation and audit trail

The [answer pipeline](../../backend/app/services/chat.py) keeps retrieval-only searches available. For generated hybrid answers, [evidence selection](../../backend/app/services/evidence.py) looks up definitions and operative provisions in retrieved documents and matching reviewed titles. [The prompt](../../backend/app/services/gemini.py) requests substantive detail when supported, up to ten cited paragraphs or tables. Checks resolve quotes or unique start/end excerpts within one source, verify selected numeric formats and preserve independent source links. An evidence mismatch can trigger one fresh attempt. No extra requests follow a timeout, blocked response or HTTP error.

The earlier [initial run](initial.json) had one timeout and a model-written refusal classified as an answer. A [diagnostic run](diagnostic.json) and its [review](diagnostic-review.json) exposed a corrupted OCR identifier. Both remain available separately. Only the last complete run is compared with the saved baseline. The final run's system instruction is recorded in test.json.

## Reproduce

From the project root, recompute the comparison offline without using Gemini or accessing PostgreSQL.

```powershell
cd backend
python -m app.compare_answers ../docs/post-llm ../docs/optimized
python -m pytest -q
```

For a new measurement, use the configured hybrid environment with the cached embedding model, psutil, optional Windows pywin32 and a Gemini key. This sends public evaluation questions and selected evidence to Google and uses API quota. Preserve the archived runs.

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m app.benchmark_answers --split test --output private-data/new-run
```

Review the new outputs independently and write a fresh review.json in that directory using the run's UTC identifier, one decision per paragraph, core correctness, relevance and reasons. Then run `python -m app.compare_answers ../docs/post-llm private-data/new-run`. The tool checks case IDs, question text, labels, models, split, top-K, review IDs and judgment counts. Repeating model calls may change answers and costs.

For release validation, use unseen questions, verify current regulatory versions against the original pages and collect independent expert labels. Report repeated runs under similar host load.
