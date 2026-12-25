# Vector search benchmark · 25 December 2026

[Executed notebook](vector-search.ipynb) · [PowerPoint](NBC-Vector-Benchmark.pptx) · [PDF](NBC-Vector-Benchmark.pdf) · [Scaling CSV](measured/scaling.csv) · [HNSW CSV](measured/hnsw.csv)

This is a local FAISS experiment alongside the NBC project. It leaves the live PostgreSQL retrieval system unchanged. It compares exact and approximate top-five neighbor search using identical query vectors. The [retrieval evaluation](../fair-comparison/README.md) measures relevance against human-readable questions and labeled passages separately.

## Exact search scaling

The first experiment follows the supplied NumPy example. It uses independent random 128-dimensional float32 vector sets, seed 0, row zero as the query, one warmup and 20 calls at K = 10.

| Stored vectors | Mean ms/query | Matrix MB |
| ---: | ---: | ---: |
| 1,000 | 0.0214 | 0.512 |
| 10,000 | 0.0997 | 5.120 |
| 100,000 | 5.8509 | 51.200 |

**Projection only.** At 100 million vectors and 384 dimensions, raw float32 storage is 100,000,000 × 384 × 4 bytes = 153.6 GB. Linear scaling gives 0.00585088 × 1,000 × 3 = 17.55 seconds per query. Search time depends on hardware, memory and selection work. This large array was never allocated.

## FAISS HNSW versus exact top-five search

The synthetic experiment uses 200 cluster centers with Gaussian noise of 0.35. Queries are sampled vectors with new noise of 0.05. The 100,000-vector run preserves the original random stream for the first 200 queries. An additional 800 queries extend the test to 1,000. The smaller synthetic sets have their own seeds. All matrices and queries are unit-length float32 vectors. A larger inner product means a closer cosine match.

The NBC row uses 46 pre-encoded public questions from the three project evaluation splits against the 2,386 saved BGE-M3 passage vectors. The benchmark excludes query encoding, the application distance filter, the database, BM25, fusion, article lookup, HTTP and Gemini.

| Dataset | Dimensions | Queries | Exact ms/query | Matrix MB | Serialized HNSW MB | Build seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Synthetic 1,000 | 128 | 1,000 | 0.0234 | 0.512 | 0.784 | 0.060 |
| Synthetic 10,000 | 128 | 1,000 | 0.2082 | 5.120 | 7.838 | 0.731 |
| Synthetic 100,000 | 128 | 1,000 | 4.9251 | 51.200 | 78.421 | 14.681 |
| NBC 2,386 | 1,024 | 46 | 0.5196 | 9.773 | 10.421 | 0.622 |

The exact times differ from the scaling example because this experiment uses clustered data, different queries and K = 5. Matrix size means raw array bytes divided by 1,000,000. Serialized index size includes the vectors and graph. Neither number measures the entire process's RAM usage. Each graph was built once with M = 32 and efConstruction = 100, including index creation and insertion.

| Dataset | efSearch | HNSW ms/query | Recall@5 | Speedup over NumPy |
| --- | ---: | ---: | ---: | ---: |
| Synthetic 1,000 | 8 | 0.0095 | 99.64% | 2.46× |
| | 32 | 0.0227 | 100.00% | 1.03× |
| | 128 | 0.0823 | 100.00% | 0.28× |
| Synthetic 10,000 | 8 | 0.0143 | 94.30% | 14.55× |
| | 32 | 0.0285 | 99.96% | 7.31× |
| | 128 | 0.1273 | 100.00% | 1.00× |
| Synthetic 100,000 | 8 | 0.0416 | 74.74% | 118.49× |
| | 32 | 0.0968 | 95.38% | 50.86× |
| | 128 | 0.2332 | 99.64% | 21.12× |
| NBC 2,386 | 8 | 0.0449 | 79.13% | 11.57× |
| | 32 | 0.1186 | 93.48% | 4.38× |
| | 128 | 0.3542 | 98.26% | 1.47× |

NumPy and FAISS used one CPU thread and one query per call. Each reported time is the median of three means after warmup. The efSearch order rotates across trials. Speedup = unrounded exact time / unrounded HNSW time. It compares two implementations as well as two algorithms. A speedup below 1 means exact search was faster. The 1.00× result rounds a small difference and is effectively a tie.

For each query, Recall@5 = number of shared row IDs in the exact and approximate top five / 5. Average over queries. Ties are judged by row ID. With 46 NBC queries there are 230 opportunities for a match. The largest efSearch recovered 226. This indicates agreement with exact vector search. It cannot establish the accuracy of a generated answer.

**Practical interpretation.** For this small NBC collection, exact top-five search is already quick. The highest tested efSearch saved 0.165 ms per query on this machine and missed four neighbor slots. Benchmark the live database and end-to-end request separately before changing production retrieval. The CPU speedup here does not transfer directly to the chatbot.

### Original 200-query batch

The example uses one batched FAISS call for 200 queries. The following numbers divide the full batch time by 200. They measure throughput, whereas the table above measures serial latency. The separate NumPy loop averaged 5.8455 ms per query. An apples-to-apples speedup is reported only for the serial comparison.

| efSearch | Batch ms/query | Matches out of 1,000 | Recall@5 |
| ---: | ---: | ---: | ---: |
| 8 | 0.0462 | 757 | 75.70% |
| 32 | 0.1131 | 947 | 94.70% |
| 128 | 0.6588 | 994 | 99.40% |

## Reproduce

The recorded run used Python 3.13.7, NumPy 2.3.5 and FAISS CPU 1.16.1 on Windows. The [benchmark script](benchmark.py) needs NumPy, faiss-cpu and threadpoolctl. The notebook also uses pandas. FAISS was installed for this benchmark in the ignored folder `backend/private-data/vector-benchmark-deps`. A normal Python environment with FAISS also works when this isolated folder is absent.

Run from the repository root in the [configured project environment](../14-Technology-guide.md). The [query encoder](encode_questions.py) needs the locally cached BGE-M3 model. The two steps run separately so the encoder is unloaded before timing. Choose a new output directory for each run.

```powershell
python docs/vector-benchmark/encode_questions.py
python docs/vector-benchmark/benchmark.py --output backend/private-data/new-vector-results
```

For just the synthetic experiments, skip the encoder and add `--synthetic-only`. The [recorded trials](measured/measurements.json) include individual pass timings. The [neighbor IDs](measured/neighbors.csv) are zero-based vector row numbers, listed in rank order. Query numbers start at one. For the 200-query batch use the first 200 query numbers of the 100,000-vector set.
