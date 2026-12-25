# Comparing NBC retrieval methods fairly

[Presentation](NBC-Fair-Comparison.pptx) · [PDF](NBC-Fair-Comparison.pdf) · [Per-query results](measured/per-query.csv) · [All timings](measured/timings.csv) · [Ranked IDs and scores](measured/results.json) · [Build measurements](measured/build.json)

## Results on 25 December 2026

| Method | MAP@5 | nDCG@5 | Mean ms/query | Median ms/query |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 0.7401 | 0.7661 | 31.6 | 28.7 |
| Dense | 0.8313 | 0.8657 | 449.7 | 378.8 |
| Hybrid RRF | 0.8472 | 0.8752 | 517.0 | 447.0 |
| RRF + rules | 0.8889 | 0.9060 | 522.0 | 473.0 |

The [split-level CSV](summary.csv) separates development, validation, test and pooled scores. BM25 was fastest. RRF with rules scored highest on this pool. All ranked IDs were stable across three passes. The 5 ms gap in mean latency between the RRF variants is small compared with the observed spread. Their P95 values were 908 and 1,070 ms. Avoid generalizing that timing gap.

### Which queries changed?

The table shows positions of the same known relevant passage. A dash means it was absent from the first five.

| Topic | BM25 | Dense | RRF | RRF + rules | Change in AP from rules | Change in nDCG from rules |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trading book (test-03) | — | — | — | 1 | +1.0000 | +1.0000 |
| Operational risk (development-09) | — | 1 | 2 | 1 | +0.5000 | +0.3691 |
| Market risk (validation-03) | — | 2 | 2 | — | −0.5000 | −0.6309 |
| Foreign exchange risk (development-03) | — | 1 | 2 | 2 | 0 | 0 |

- For “What does the trading book include?” the article lookup recovered the definition in `NBC051_p2_c6` ahead of examples. For the operational-risk query, the rules promoted the definition in `NBC069_p2_c6` above a formula.
- For “Explain market risk.” the correct labeled definition is also in `NBC051_p2_c6`. Five passages repeating the regulation title received priority 6. The definition received priority 5 because it contains “purpose”. The fixed result limit removed it. A useful next experiment would give explicit definitions priority over repeated titles for explanatory questions.
- For foreign exchange risk, dense search found the labeled passage first. Fusion moved it down to rank 2. Fusion changes the order even when a dense match was already good.

Across 24 answerable questions, fusion improved AP over dense on four, hurt three and tied on 17. Adding the rules to fusion improved AP on two, hurt one and tied on 21. The +0.5 and −0.5 effects cancel. The one trading-book gain accounts for the net MAP change of 1/24. The paired six-positive test split alone hides the validation regression.

## What is held constant

All four methods use the same PostgreSQL collection of 2,386 passages from 77 document IDs. They use the same [development](../../backend/evaluation/hybrid.json), [validation](../../backend/evaluation/hybrid_validation.json) and [test](../../backend/evaluation/hybrid_test.json) questions and binary relevance labels. The unit is a passage ID. The cutoff is five for everyone.

1. **BM25** runs the project's SQL keyword scorer over the collection without the dense candidate filter.
2. **Dense** encodes the query locally with BGE-M3 and orders candidates by pgvector cosine distance, using the application's 0.65 distance limit.
3. **Hybrid RRF** uses up to 50 candidates from each method, retains BM25 hits that are also dense candidates and combines the two lists with reciprocal rank fusion. Both weights are 1 and the rank constant is 60.
4. **RRF + rules** adds the application's reviewed metadata and article lookup. The rules may add a passage outside the first five as well as reorder existing hits. This comparison measures that whole step.

The experiment uses the functions from [hybrid.py](../../backend/app/services/hybrid.py) and [evidence.py](../../backend/app/services/evidence.py). It stops before topic filtering, context preparation, prompting and generation. The [separate application benchmark](../evaluation-current/README.md) measures response generation, CPU, RAM, verification and refusals. Gemini does not rank these lists.

## Scoring

All 46 questions ran three times in each method, giving 552 timed requests. Each pass shuffles the question and method order using a recorded seed. Timing includes query encoding where applicable, database work, fusion and the rule lookup when enabled. It excludes server startup, opening the shared read-only connection, warming the model and term statistics, HTTP, browser work and generation. It measures serial, warm retrieval on this machine. Query latency can change with system load.

We score each question once using its first ranking. There are 24 questions with known positives and 22 without them. The 22 contribute to time measurements only. They have no ideal ranking with a positive gain. A separate refusal test is more informative for them. The 12-question test split contains six positives. All three splits have previously been inspected, so even the test results are regression measurements.

- **AP@5** for one query is the sum of precision at each relevant rank through rank five, divided by the total number of known relevant passages. Misses contribute zero. **MAP@5** averages those AP values across answerable questions.
- **DCG@5** sums `relevance(i) / log2(i + 1)` from rank 1 to rank 5. **nDCG@5** divides that sum by the best possible DCG for that question. The reported value averages per-query nDCG. The binary judgments use gain 1 for a labeled passage and 0 for all other hits.
- Example with one known positive at rank 2 gives AP@5 of 0.5 and nDCG@5 of about 0.631. Moving that passage to rank 1 gives 1.0 on both. With one label per query, MAP@5 equals MRR@5. Several development questions have more than one positive, so this shortcut does not work for the pooled set.

Unlabeled passages can be relevant. Small changes on a few questions cannot demonstrate a general winner. For stronger conclusions, collect judgments on pooled results from all four methods, use unseen questions and repeat the timing under controlled load.

## Build and storage accounting

| Quantity | Measurement | What it includes |
| --- | ---: | --- |
| BM25 feature build | 4.31 s | Median of three local in-memory reconstructions of token counts and passage lengths from 2,386 existing texts. Each matched all stored values. Excludes fetching rows and database writes. |
| Dense feature preparation | 156.266 s | Saved [Colab notebook](../../RAG/src/dense_search/dense_vector_search.ipynb) cell 4 (zero-based) includes loading the model, encoding 2,386 chunks and saving vectors. |
| Historical ChromaDB build | 5.229 s | Notebook cell 10 includes creating, populating and copying the collection. This is an earlier preparation step. |
| PostgreSQL build | Unavailable | No original build log was available. No table was recreated for this benchmark. |
| Keyword fields / vector fields | 1.47 / 9.33 MiB | Sum of PostgreSQL column sizes for term counts plus lengths, and for embeddings. These fields are shared inputs, not standalone indexes. |
| PostgreSQL physical indexes | 0.125 MiB | Only the primary-key B-tree was present. There was no separate BM25 or HNSW index. |
| Chunks relation / database | 15.88 / 23.47 MiB | Relation includes indexes and is already part of the database. |
| Local BGE-M3 weights | 2.12 GiB | Main cached PyTorch checkpoint, 2,271,145,830 bytes. Excludes tokenizer, other cache revisions and runtime memory. BM25, fusion and rules add no neural model. |

These build stages used different machines and scopes. Do not add their times or treat them as a controlled build-speed comparison. Full indexing time requires timing a new build on a separate database from the same starting artifacts. No Gemini weights are downloaded or measured.

## Reproduce

Use the [configured hybrid environment](../14-Technology-guide.md) with the local model cache and existing read-only collection. Run from the project root with a fresh output directory.

```powershell
python docs/fair-comparison/run.py backend/private-data/new-comparison
python docs/fair-comparison/build_cost.py
```

[run.py](run.py) writes results, per-query rows and timing traces. [build_cost.py](build_cost.py) prints a separate JSON report after checking the saved notebook metadata and keyword features. Record those results separately from the existing measurements. Neither command needs the Gemini API.

