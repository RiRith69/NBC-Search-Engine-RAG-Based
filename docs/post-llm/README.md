# NBC search before and after Gemini

**Five of six answerable questions received an answer.** Three covered the essential facts in the reference passage. One cloud request timed out. On the six questions labeled unsupported, the system declined to answer all six. This small run identifies specific problems to fix. It cannot establish production accuracy.

[Open the side-by-side CSV](comparison.csv) · [Measurements and model outputs](test.json) · [Case judgments](review.json) · [Reference labels](../../backend/evaluation/hybrid_test.json)

## What changed

On 25 December 2026 Cambodia time, a single warmed FastAPI process served the same 12 test questions first with generation off and then on, one request at a time. Both passes used the same seeded shuffle, top five, prepared context, BGE-M3 on CPU, BM25, vector search, RRF and 2,386 chunks from 77 document IDs. Startup (34.19 s) and one priming retrieval are excluded. Requests include loopback HTTP and serialization. Browser rendering is outside the timer.

The comparison remeasures retrieval in the same process. The [earlier baseline](../pre-llm/README.md) pooled different splits and repeated questions, so its average would answer a different question.

## Speed and computing resources

| Measurement | Retrieval only | Retrieval + Gemini |
| --- | ---: | ---: |
| Requests | 12 | 12 |
| Mean end-to-end | 0.714 s | 4.498 s |
| P50 end-to-end | 0.646 s | 2.540 s |
| P95 end-to-end | 1.205 s | 31.307 s |
| Mean for the same five questions that generated answers | 0.814 s | 3.186 s |
| Mean retrieval stage | 0.698 s | 0.443 s |
| Serial requests per second | 1.399 | 0.222 |
| Total measured wall time | 8.58 s | 53.98 s |
| Local process CPU time | 32.45 CPU-s | 39.64 CPU-s |
| CPU time per request | 2.70 CPU-s | 3.30 CPU-s |
| Process CPU share of 12 logical processors | 31.53% | 6.12% |
| Mean process RAM (RSS) | 1,980.2 MiB | 1,965.8 MiB |
| Peak sampled process RAM | 1,981.2 MiB | 1,980.8 MiB |
| Mean host CPU | 95.14% | 30.59% |
| Mean host RAM in use | 15,722.4 MiB | 15,630.6 MiB |
| Mean busiest host GPU engine | 6.51% | 4.45% |
| PostgreSQL database size | 23.47 MiB | 23.47 MiB |
| Gemini attempts | 0 | 7 |
| Reported Gemini tokens | 0 | 6,807 |

**Interpretation.** The median request took 3.93 times as long with generation. The mean was 6.30 times as high because one request hit the read timeout. At 12 observations the nearest-rank P95 is the maximum. Five searches had no usable matches and skipped Gemini. Of seven calls, five produced answers, one declined and one timed out. The median Gemini HTTP duration was 3.142 s. Completed responses reported 5,232 input and 1,575 output tokens. The timeout had no usage report.

CPU time sums work across threads. CPU share fell while the process waited for cloud responses, even though total CPU work increased. The process includes the local client, sampler and API. PostgreSQL runs separately. Google server resource usage is unknown. The sampler recorded 39 and 256 readings at a nominal 200 ms interval. Other workloads, memory pressure and running retrieval first can affect these figures. The retrieval stage ran faster on the second pass with identical rankings. This observation does not demonstrate that Gemini speeds up retrieval.

## Retrieval scores

| Measure | Before | After |
| --- | ---: | ---: |
| Precision@5 | 16.67% | 16.67% |
| Recall@5 | 83.33% | 83.33% |
| Hit@5 | 83.33% | 83.33% |
| MRR@5 | 0.8333 | 0.8333 |
| Unsupported questions rejected by the relevance check | 5/6 | 5/6 |
| Unsupported questions receiving no answerable result at the final step | 5/6 | 6/6 |

All raw, checked and prepared lists had the same IDs and ordering in both runs. For the hotel discount question, text about credit cards passed the relevance check. Gemini declined because the passage did not establish the discount. The correct trading-book definition was absent from the top five in both runs.

Each answerable question has only one labeled passage, so even perfect retrieval scores at most 20% Precision@5 with these labels. Other passages can also be relevant.

## Answer quality

Retrieval alone has no generated statements to score. The following measures apply only to the Gemini run. Automated checks compare IDs, quotes and API outcomes. Codex separately reviewed the statements against the indexed passages and expected facts. This is a provisional assessment by one AI reviewer. Independent NBC subject-matter review is still needed.

| Measure | Calculation | Result |
| --- | --- | ---: |
| Answer coverage | Answered / answerable | 5/6 (83.33%) |
| Core correctness | Answers covering the essential reference facts / answerable | 3/6 (50%) |
| Core correctness among returned answers | Correct core answers / answers | 3/5 (60%) |
| Answer relevance | On-topic answers / answers | 5/5 (100%) |
| Faithfulness to the cited passage | Fully supported statements / statements | 12/15 (80%) |
| Unsupported or overstated statement rate | Statements missing support or qualifiers / statements | 3/15 (20%) |
| Quote integrity | Matching quote and prepared rank / statements | 15/15 (100%) |
| Official link coverage | Statements with an NBC URL / statements | 15/15 (100%) |
| Exact labeled citation match | Statements citing the single labeled chunk / statements | 6/15 (40%) |
| Answerable questions citing the labeled chunk | Answers with at least one reference hit / answerable | 4/6 (66.67%) |
| Correct abstention | Evidence-based refusals / unsupported questions | 6/6 (100%) |

A correct core answer can still contain a weak extra statement. A matching quote proves text provenance only. In Chrome, the eight distinct linked PDF files returned HTTP 200 with PDF content types. The check does not establish that every page number survived OCR and indexing accurately or that each source is still in force.

| Test case | Finding |
| --- | --- |
| 01 · Foreign currency | Correct definition. One additional statement omitted a condition on guarantees. |
| 02 · Encumbrance | Correct distinction. One statement described a restriction as complete prevention. |
| 03 · Trading book | Related examples, missing the defining trading or hedging purpose. |
| 04 · Loan classification | Included the required interval and qualifying classification. Check which version applies. |
| 05 · Capital buffer | Timeout after 31.31 seconds. Counts as a missed answer, never a correct refusal. |
| 06 · Foreign exchange controls | Omitted when controls must operate. One claim broadened the scope beyond applicants. |
| 07–12 · Unsupported | Five stopped before Gemini. One reached Gemini and received an evidence-based refusal. |

## Formulas and reproduction

For each of the six answerable queries let H be the number of unique labeled hits in the first five results, R the number of known relevant passages and r the first relevant position. Average H/5 for precision, H/R for recall, 1 if H > 0 else 0 for hit rate, and 1/r or 0 for MRR. Evaluate unsupported questions separately. An unavailable provider never counts as an evidence-based refusal.

Mean latency = sum of elapsed request times / request count. Percentile p uses sorted position ceil(p × count), starting at 1. Throughput = count / measured wall time. CPU share = 100 × process CPU seconds / (wall seconds × logical processors). Memory in MiB = bytes / 1,048,576. Use the arithmetic mean and maximum of sampled RSS. The database size comes from PostgreSQL's pg_database_size.

Run from the project root in your configured hybrid environment with psutil and, for Windows GPU counters, pywin32. The first command recalculates the reviewed scores offline. The final command starts a temporary local server and consumes cloud quota for public queries with selected evidence.

```powershell
cd backend
python -m app.benchmark_answers --output ../docs/post-llm --review ../docs/post-llm/review.json
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m app.benchmark_answers --split test
```

The new run writes `backend/private-data/answers/test.json`. Use a separate `--output` directory to preserve multiple runs. For a fresh review, use the new UTC run identifier, assess each generated statement against its full passage, and set one boolean per claim in order. Mark whether each answer addresses the question and covers its core facts. Reuse the structure in [review.json](review.json) and run `python -m app.benchmark_answers --review path/to/new-review.json`. The scorer rejects missing answers, mismatched claim counts and a different run identifier.

The next evaluation should expand the labels, verify source pages, repeat the tests under more stable load and check the missing conditions in cases 01, 02 and 06. Keep the held-out results separate from any future prompt tuning.
