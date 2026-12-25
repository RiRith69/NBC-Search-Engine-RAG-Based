# Results and Discussion | Speaker notes

[PowerPoint with presenter notes](NBC-Results-and-Discussion.pptx) ? [PDF](NBC-Results-and-Discussion.pdf)

Present slides 1 to 6 in about four minutes. Keep A1 and A2 for questions about scaling and indexing. For a vector-search-only discussion, use slides 5 and 6 alongside A1.

**Opening**  We measured three things separately. How well did the system rank NBC passages? Did the answers follow from those passages? Would faster vector search noticeably improve the experience?

## 1 ? Hybrid search with rules had the best ranking scores

We ran each method on the same 46 questions three times. We used all 46 for timing and scored the 24 with known relevant passages once. MAP rewards finding relevant passages early, and nDCG gives less credit for a relevant passage lower in the list. Both use the first five results. We pooled development, validation and test questions, so these are results on familiar examples.

BM25 was fastest at about 32 milliseconds. Combining vector search and BM25 through reciprocal rank fusion, or RRF, and then applying evidence rules gave the highest scores in this sample. These timings stop before Gemini. The five-millisecond difference between the two RRF variants is small relative to the timing variation.

[View the supporting measurements](../fair-comparison/summary.csv)

## 2 ? The rules helped two queries and hurt one

For the trading-book question, RRF found examples and allocation rules. The article lookup recovered the definition and moved it to first place. For operational risk, a definition replaced a formula at the top.

For market risk, five passages repeating the title outranked the labeled definition. This gives us a concrete rule to test. When someone asks for a definition, we should check whether the definition deserves more weight than the title. The gain and loss of half a point cancel, leaving the trading-book question responsible for the net MAP gain.

[View the supporting measurements](../fair-comparison/measured/per-query.csv)

## 3 ? All 11 quotes matched, but two paragraphs overreached

We checked quote matching separately from the meaning of the answer. All eleven quotes came from the selected passages. In one paragraph, the model narrowed a condition about asset restrictions. In another, a timing requirement came from a different passage than the citation. Nine paragraphs were fully supported by their own sources.

The system also withheld an answer to the capital-buffer question after verification failed, even though the right passage ranked first. In the hotel-discount case, the text acknowledged missing evidence but the API marked it answered. We counted that as a missed refusal. These judgments are provisional and the questions were previously reviewed.

[View the supporting measurements](../evaluation-current/review.json)

## 4 ? Enabling answers added 4.31 seconds per request

The mean time rose from 0.339 seconds for retrieval alone to 4.653 seconds with answers enabled. This is a separate end-to-end API test. It includes five quick no-results responses in the generated-answer run. Seven requests reached Gemini. The slowest, about a hotel discount, took 23.36 seconds. With just twelve observations, that maximum is also the nearest-rank P95.

Local RAM increased by about four MiB. Average CPU share fell because the application waited for the remote model, even while CPU seconds per request increased. These figures exclude Google's hardware. The most useful speed investigation would start with request timeouts and the time spent waiting for generation.

[View the supporting measurements](../evaluation-current/README.md)

## 5 ? On 100,000 vectors, HNSW traded speed for recall

We tested a separate FAISS index to see what might happen if the collection grows. The exact NumPy scan is the reference. HNSW explores a graph. The efSearch setting controls how many candidates it considers. Recall here means the fraction of exact nearest neighbors recovered, rather than a judgment about the relevance of the passage to a banking question.

At 32, the search was about 51 times faster and found 95.38 percent of the exact neighbors. Increasing the setting to 128 raised that to 99.64 percent. The speedups compare these two implementations on synthetic data and cannot be applied to the live chatbot.

[View the supporting measurements](../vector-benchmark/measured/hnsw.csv)

## 6 ? Exact search is already fast on the NBC collection

For the real NBC vectors, the exact scan took about half a millisecond. At efSearch 128, HNSW matched 226 of 230 neighbor positions and saved about 0.17 milliseconds. That saving is small compared with the seconds users spend waiting for a generated response. The FAISS experiment ran separately from the application, so we cannot claim the website became faster.

My recommendation is to keep exact retrieval for this collection, improve how we rank definitions and verify citations, and repeat the tests on unseen questions. If the collection grows, we can benchmark an approximate index inside the actual database.

[View the supporting measurements](../vector-benchmark/README.md)

## A1 ? Exact search used 51.2 MB for 100,000 vectors

This is the separate top-ten experiment from the example code. It repeats one query, unlike the top-five experiment using one thousand distinct queries. That is why the two exact-search times differ. Matrix storage scales exactly with the number of vectors times the dimension times four bytes. Search time can change with memory bandwidth and cache behavior. We never allocated a 100-million-row array.

[View the supporting measurements](../vector-benchmark/measured/scaling.csv)

## A2 ? What it cost to build and store the indexes

The local keyword timing measures term counts and lengths in memory. The dense time comes from a saved Colab notebook cell that includes loading BGE-M3, encoding and saving the vectors. A separate historical ChromaDB creation and copy took 5.23 seconds. These stages cannot be added or compared as if they ran in the same environment.

The PostgreSQL relation occupies 15.88 MiB including its 0.125 MiB primary-key index. The database as a whole occupies 23.47 MiB. The original database build time was unavailable. The FAISS sizes include the stored vectors and graph. The 2.12 GiB model size describes the cached BGE-M3 checkpoint.

[View the supporting measurements](../fair-comparison/README.md)

## Suggested closing

The hybrid system achieved the best ranking scores on these questions. The gain came from very few queries, and two paragraphs still lacked full support. I would improve definition ranking and citation checks first, then repeat the evaluation with unseen questions before changing the search index.
