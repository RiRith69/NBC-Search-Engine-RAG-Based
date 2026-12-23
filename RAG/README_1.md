# NBC Search Engine

## Project Overview

This repository is a notebook-based search prototype for National Bank of Cambodia (NBC) regulatory documents. It contains document extraction and preprocessing experiments, a dense semantic retrieval workflow, keyword-retrieval notebooks, and a hybrid-search evaluation notebook using PostgreSQL/pgvector.

Despite the RAG project context, the code currently implements retrieval rather than end-to-end Retrieval-Augmented Generation: there is no LLM call, prompt construction, answer synthesis, or user-facing service. The dense-search notebook returns matching passages and their metadata for inspection.

## Project Objectives

- Prepare NBC regulatory PDFs for text search.
- Explore semantic and lexical retrieval over document text.
- Compare retrieval methods and evaluate them against manually supplied relevance labels.

These objectives are inferred from the notebooks; no separate product specification was found.

## Key Features

- PDF text extraction with PyMuPDF and conditional OCR with Tesseract.
- Notebook-based text cleanup, tokenization, and document-ID assignment.
- Article-aware and sentence-aware chunking experiments.
- Dense embeddings using `BAAI/bge-m3`, saved as NumPy arrays and loaded into a persistent Chroma collection.
- Semantic search with optional document-ID or Prakas-number filtering; results include chunk text, score, document ID, page, and source filename.
- Separate BM25 and Boolean retrieval experiments, including BM25 ranking and Boolean `AND`/`OR`/`NOT` queries.
- Hybrid dense-plus-BM25 retrieval and evaluation over a PostgreSQL/pgvector `chunks` table.
- Chunk and retrieval checks in notebooks; these are not an automated test suite.

## Technology Stack

| Area | Technologies found in the repository |
|---|---|
| Language and execution | Python 3 notebooks; notebook code includes Google Colab-specific paths and Drive mounting |
| PDF processing / OCR | PyMuPDF (`fitz`), `pytesseract`, Pillow, Tesseract OCR |
| Text processing | NLTK; Python regular expressions |
| Dense embeddings | Sentence Transformers, `BAAI/bge-m3`, NumPy |
| Dense vector store | ChromaDB with a persistent local-folder client |
| Lexical retrieval | Handwritten BM25 and Boolean indexes; scikit-learn is imported for a planned TF-IDF notebook |
| Evaluation / visualization | pandas and matplotlib in notebook experiments |
| Optional infrastructure | Docker Compose service using `pgvector/pgvector:0.8.0-pg16` |

There is no dependency manifest or pinned environment file. Dependencies are installed selectively in notebook cells, so the complete environment is not reproducibly specified.

## System Architecture

The diagram shows the separate Chroma-based dense-search path, lexical-search path, and PostgreSQL/pgvector hybrid-evaluation path. The hybrid evaluation notebook queries an already populated `chunks` table; the repository does not provide a complete database ingestion workflow.

```mermaid
flowchart TD
    PDF[PDF regulations] --> EXTRACT[PyMuPDF text extraction]
    EXTRACT --> OCR[Conditional Tesseract OCR]
    OCR --> JSON[Per-page extracted JSON]
    JSON --> CLEAN[Notebook cleanup and tokenization]
    CLEAN --> CHUNK[Dense-search chunking]
    CHUNK --> EMBED[BAAI/bge-m3 embeddings]
    EMBED --> NPY[NumPy embedding file]
    EMBED --> CHROMA[Persistent Chroma collection]
    QUERY[Search query] --> QEMBED[Query embedding]
    QEMBED --> CHROMA
    CHROMA --> RESULTS[Top matching chunks and metadata printed in notebook]

    CLEAN --> TOKENS[Tokenized JSON]
    TOKENS --> BM25[BM25 notebook]
    TOKENS --> BOOL[Boolean retrieval notebook]
    TOKENS -. planned, incomplete .-> TFIDF[TF-IDF notebook]
    HYBRID[Hybrid evaluation notebook] --> PG[PostgreSQL / pgvector chunks table]
```

The diagrams describe notebook code, not a continuously running system. Users run cells manually, and the notebooks read and write files on Google Drive paths.

## RAG Workflow

1. **Load documents:** The repository contains PDF regulations under `data/LASTEST PRAKAS`. The extraction notebook instead expects PDFs under a Google Drive folder.
2. **Extract pages:** PyMuPDF reads embedded text. Pages with fewer than 30 characters are treated as OCR candidates; Tesseract is configured for English and Khmer (`eng+khm`) at 300 DPI. Install both language data packages before running OCR.
3. **Clean and tokenize:** Notebook cells normalize text, remove selected headers and OCR artifacts, and tokenize pages. Separate cells and notebooks handle different stages and examples.
4. **Assign IDs:** [`clean-file.ipynb`](./src/ingestion/clean-file.ipynb) assigns sequential `NBC001`-style IDs in natural filename order. Other notebooks expect renamed tokenized data.
5. **Chunk for dense search:** [`dense_vector_search.ipynb`](./src/dense_search/dense_vector_search.ipynb) uses article-aware splitting when article markers are detected. Non-article documents up to 1,200 characters remain whole; longer ones are split by sentence, and oversized sentences use fixed character chunks. Defaults include 800 characters and 150 characters of overlap for applicable splits. Chunk metadata includes document ID, Prakas number, source filename, page number, and article-detection status.
6. **Embed and store:** `BAAI/bge-m3` encodes normalized vectors. The notebook saves an `.npy` matrix and adds chunk text, IDs, embeddings, and metadata to the Chroma collection `nbc_regulations`.
7. **Retrieve:** The query is embedded with the same model and sent to Chroma. The notebook prints the nearest chunks and metadata; it does not pass them to an LLM or generate an answer.

```mermaid
sequenceDiagram
    participant User
    participant Notebook
    participant Model as BAAI/bge-m3
    participant Chroma
    User->>Notebook: Enter query
    Notebook->>Model: Encode query (normalized)
    Model-->>Notebook: Query vector
    Notebook->>Chroma: Query top-k (optional metadata filter)
    Chroma-->>Notebook: Chunk text, distances, metadata
    Notebook-->>User: Print ranked snippets, score, document, page, source
```

## Project Structure

```text
.
|-- docker-compose.yml
|-- hybrid_search_evaluation.ipynb
|-- sql/
|   `-- init.sql/                 # Present as a directory, not an SQL file
|-- src/
|   |-- dense_search/
|   |   |-- dense_vector_search.ipynb
|   |   `-- dense_vector_search_testing.ipynb
|   |-- ingestion/
|   |   |-- main.ipynb
|   |   `-- clean-file.ipynb
|   `-- keyword_search/
|       |-- NBC_BM25.ipynb
|       |-- NBC_BM25_v2.ipynb
|       |-- NBC_Boolean.ipynb
|       |-- NBC_Boolean_v2.ipynb
|       `-- NBC_TFIDF_v1.ipynb
`-- data/                         # Ignored by Git; PDFs and working/generated artifacts
    |-- LASTEST PRAKAS/
    |-- extracted/
    |-- cleaned/
    |-- tokenized/
    |-- tokenized_renamed/
    |-- chunks/
    |-- embeddings/
    |-- vector_store/
    `-- inspect_out/
```

The data tree also contains `doc_type/` and `prokas_doc/` folders and associated inspection outputs. It is ignored by `.gitignore`, as are `.env` and `__pycache__/`. The current workspace has 78 PDFs in `data/LASTEST PRAKAS`; the extracted, cleaned, and tokenized stage directories each contain 77 files. A notebook's saved output reports 78 files, so the corpus counts and expected IDs should be reconciled before relying on evaluation results.

## Installation and Setup

No `requirements.txt`, `pyproject.toml`, setup script, or environment lock file is present. The notebooks contain inline installs for some packages, including `sentence-transformers`, `chromadb`, `PyMuPDF`, and `rank_bm25`; other imports include NumPy, pandas, NLTK, scikit-learn, matplotlib, Pillow, and `pytesseract`. The extraction notebook also contains Colab shell commands to install Tesseract and its English language data.

The notebooks are written for manual execution in Google Colab: they mount Google Drive and use `/content/drive/...` paths. They are not configured as a local Windows application. Before running any cells, review their input/output paths and warnings below. No database migration or app setup command is defined.

## Environment Configuration

- The notebooks use hard-coded Google Drive paths; there is no centralized application configuration.
- [`docker-compose.yml`](./docker-compose.yml) supports the variables `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`, each with a Compose fallback. The hybrid evaluation notebook reads `DATABASE_URL` from the ignored `.env` file; do not commit credentials.
- The Compose service publishes PostgreSQL on host port `5433` and uses a named volume for its database data.
- The hybrid evaluation notebook connects to PostgreSQL/pgvector. The other dense-search notebook uses Chroma instead.

## How to Run the Project

There is no single application entry point, CLI, web server, or local run command. To explore the prototype, open the relevant `.ipynb` in VS Code/Jupyter or Google Colab as appropriate, configure its paths and environment, and execute cells selectively in order.

The hybrid evaluation notebook expects a populated PostgreSQL `chunks` table and a valid `DATABASE_URL`. The Compose file defines the `pgvector_db` service, but its configured bind mount refers to `./sql/init.sql`, which currently exists as a directory rather than a SQL file; fresh database initialization therefore needs attention. The notebook does not populate the table itself.

## API Endpoints

No HTTP API, route handlers, request/response models, or authentication middleware were found. Search functions such as `semantic_search`, `rank_bm25`, and `boolean_search` run inside notebooks and print or return notebook-level results; they are not API endpoints.

## Document Ingestion Process

[`main.ipynb`](./src/ingestion/main.ipynb) contains PDF extraction and OCR code. It builds per-page JSON containing a document ID, title, source filename, page count, and page text, and also writes a combined JSON output. Cleanup and tokenization logic are provided in additional cells; [`clean-file.ipynb`](./src/ingestion/clean-file.ipynb) handles sequential document IDs.

There is a path mismatch to resolve before running extraction: the notebook lists PDF names from `/content/drive/MyDrive/NBC_PDFs` but later opens each file as `/content/<filename>`. The repository's local PDF folder is not wired into that path. The current cleanup/tokenization workflow is notebook-based rather than a single repeatable ingestion command.

The extraction notebook now requests English and Khmer OCR and the cleaning regex retains Unicode word characters. Existing extracted text, chunks, and embeddings are unchanged until the affected PDFs are reprocessed. The hybrid BM25 preprocessor remains English-token oriented, so Khmer keyword retrieval still needs language-aware tokenization.

## Retrieval and Generation Process

### Dense retrieval

The dense notebook builds chunk text, normalizes `BAAI/bge-m3` embeddings, and stores them in:

- `data/chunks/chunked.json`
- `data/embeddings/nbc_bge_m3_embeddings.npy`
- `data/vector_store/chroma_db/` (Chroma collection `nbc_regulations`)

Queries are embedded and matched with Chroma's cosine-space collection. The notebook can filter by `document_id` or `prakas_no` and prints similarity, chunk ID, page, source filename, and a text excerpt. The source reference is a stored PDF filename and page, not a generated hyperlink or a verified citation.

### Keyword retrieval

- `NBC_BM25.ipynb` and `NBC_BM25_v2.ipynb` implement ranked BM25 retrieval. The newer notebook also supports file- and page-level indexes, stemming, stop-word options, and evaluation helpers.
- `NBC_Boolean.ipynb` and `NBC_Boolean_v2.ipynb` implement unranked Boolean retrieval. The newer notebook supports a parser for `AND`, `OR`, `NOT`, parentheses, and a positional phrase-search experiment.
- `NBC_TFIDF_v1.ipynb` includes setup, text preparation, and unit preparation, but ends after importing `TfidfVectorizer` and NumPy. No vectorizer fitting, TF-IDF search, or ranking implementation is present.

### Answer generation

No LLM provider/client, prompt template, context assembly for an LLM, response-generation function, or generated answer citation flow was found. The project is currently a retrieval/search prototype, not an end-to-end RAG answer system.

## Current Implementation Status

| Component | Status | Evidence / qualification |
|---|---|---|
| PDF extraction and OCR | Partially implemented | Notebook code supports `eng+khm`; paths need manual setup, local inputs do not match the extraction path, and existing outputs need rebuilding. |
| Cleanup and tokenization | Partially implemented | Notebook stages exist, but processing is split across cells and specific files/paths. Cleanup preserves Unicode text; hybrid BM25 tokenization remains English-oriented. |
| Document ID assignment | Implemented as a notebook operation | IDs are assigned in filename order, but the operation rewrites JSON files when `DRY_RUN` is false. |
| Chunking | Implemented in notebook experiments | Multiple chunking iterations exist; character lengths and article detection are heuristic. |
| Dense embeddings and Chroma retrieval | Implemented in the notebook prototype | Persistent store, query encoding, metadata filtering, and result printing are coded. Expected record counts in verification cells are hard-coded and may not match the current corpus. |
| BM25 search | Implemented in notebooks | Ranked document retrieval and evaluation helpers exist; relevance labels include drafts and TODOs. |
| Boolean search | Implemented in notebooks | Boolean operators and parsing exist; phrase search is a bonus experiment and has a stop-word limitation. |
| TF-IDF search | Incomplete | No fitting or retrieval stage is present in `NBC_TFIDF_v1.ipynb`. |
| LLM answer generation | Missing | No LLM integration or prompt pipeline was found. |
| API, frontend, auth | Missing | No web application, endpoints, or access-control code was found. |
| PostgreSQL/pgvector integration | Used for hybrid evaluation | `hybrid_search_evaluation.ipynb` queries an existing `chunks` table; it does not ingest data. The separate dense-search notebook uses Chroma. |
| Automated tests | Missing | Validation and evaluation cells exist in notebooks; no formal test suite or test runner configuration was found. |

## Known Limitations and Static-Inspection Findings

- Notebook code is Colab-oriented and depends on paths and runtime state; there is no packaged local application.
- The extraction notebook's Drive listing path and PDF-open path differ.
- Current corpus counts (78 PDFs versus 77 files in several derived stages) do not match a notebook's saved 78-file output. Dense-search verification also asserts a fixed expected count of 2,386 chunks and 1,024 dimensions; these are notebook expectations, not independently verified guarantees for the current data.
- Dense chunking uses character-based boundaries. Token counts are checked in a notebook, but the pipeline does not automatically re-chunk based on the tokenizer's limit.
- Existing extracted/chunked data retains its previous OCR and cleaning results until it is rebuilt. Khmer lexical BM25 matching is not implemented.
- BM25 evaluation relevance labels are incomplete or explicitly marked draft. Boolean evaluation also has draft labels and empty relevance sets.
- Boolean phrase positions are created after stop-word removal, so a phrase query may treat words separated by a removed stop word as adjacent.
- The Chroma rebuild cell deletes its existing local and Drive Chroma directories before recreating them. The ID-assignment cell has `DRY_RUN = False` and rewrites JSON files. Review these cells and back up data before any manual execution.
- The Compose bind source `sql/init.sql` is a directory, not an SQL file. No schema file is present at that path.
- `.gitignore` excludes all of `data/`; the PDFs, intermediate JSON, embeddings, and vector store are not tracked by Git.

## Future Improvements

1. Create a reproducible Python package or application entry point with pinned dependencies and centralized configuration.
2. Make ingestion paths consistent, deterministic, and safe to rerun; add explicit dry-run/backup behavior for data-changing steps.
3. Preserve multilingual text and configure the OCR languages required by the corpus.
4. Reconcile source and derived corpus counts; make chunking and database checks derive expectations from the loaded data.
5. Complete and evaluate TF-IDF; replace draft relevance judgments with verified labels and repeatable retrieval tests.
6. Decide whether Chroma or PostgreSQL/pgvector is the intended vector store, then remove or implement unused database configuration.
7. If full RAG is a project goal, add a verified LLM integration, prompt/context construction, grounded answer generation, and source citations.
8. Add an API and frontend only if a user-facing service is intended; include authentication and operational error handling as appropriate.

## Troubleshooting

- **Google Drive path not found:** Mount Drive in Colab and check the paths hard-coded in that notebook. The extraction notebook uses two different locations for listing and opening PDFs.
- **Tesseract or OCR errors:** Install Tesseract plus English and Khmer language data in the runtime. Current extraction code requests `eng+khm`.
- **Missing Python module:** There is no complete dependency manifest. Check the notebook's imports and setup cells; package versions are not pinned.
- **Model download or memory issues:** Sentence Transformers downloads `BAAI/bge-m3` and encodes the corpus in batches. Confirm the runtime has network access, disk space, and sufficient memory.
- **Unexpected document/chunk count:** Compare the input JSONs, document IDs, chunk file, embeddings, and Chroma collection. Several notebook checks assume fixed corpus sizes.
- **Database service fails during initialization:** Check the `sql/init.sql` bind mount; the current host path is a directory, not the expected SQL file.
- **Unexpected data loss on rerun:** Inspect the Chroma rebuild and ID-renaming cells before executing them; they delete/rewrite data at their configured paths.

## Hybrid Search Evaluation Notebook: Plain-Language Guide

This section explains the saved outputs in [`hybrid_search_evaluation.ipynb`](./hybrid_search_evaluation.ipynb). Cell numbers below mean the cell's position from the top of the notebook, counting Markdown cells too. Timings and random samples can change when the notebook is run again.

### The most important thing to know

The notebook's 30 evaluation questions are marked **SYNTHETIC**. The evaluation cell creates each question by copying 12 words from a random chunk, then labels that original chunk as the correct answer. This is useful to check that the notebook runs from beginning to end, but it naturally favors keyword search because the question repeats the chunk's exact words.

As a result, the reported quality numbers are **not a fair measurement of how well the system answers real users' questions**. Replace the synthetic set with questions that people would actually ask and manually mark the relevant chunks or documents before using the scores to choose a search method.

### Setup and database outputs

- **Cell 4 — `imports OK`:** The Python libraries needed by the notebook imported successfully. This does not test the database or retrieval yet.
- **Cell 8 — database check:** The connection reached PostgreSQL and found pgvector version `0.8.0`. The table contains **2,386 chunks from 77 documents**, with an average stored chunk length of about **55.9 tokens**. Each embedding has **1,024 numbers**, as expected for the configured model.
- The output lists four indexes: a unique chunk-ID index, an HNSW vector index, a GIN keyword index, and a document-ID index. **An index existing does not mean PostgreSQL used it for a query**; the query-plan output below shows what happened during this run.
- The database's `hnsw.ef_search` is **40**, while the notebook requests **50 candidates**. The notebook warns that an HNSW search may return fewer candidates than requested at this setting. The separate query-plan output indicates that the HNSW index was not used for the measured query, so treat this as a setting to revisit when the planner starts using that index.
- The report's BM25 settings are `k1=1.5` and `b=0.75`. `MAX_DF_RATIO=None` means it does not skip common query words, and `df cache=False` means document frequencies are looked up again rather than reused from a cache. `top_k=5` is the number of final results; `candidates=50` is the number each search method tries to supply to fusion; `RRF k=60` is the rank-fusion smoothing value, not a result count.

### Embedding model and keyword preparation

- **Cell 10 — model load:** `BAAI/bge-m3` loaded successfully. The saved output says loading took **571.2 seconds** on that run. This is model loading (which can include a first download), not the time for every individual search. The `IProgress` and Windows symlink messages are warnings; they did not prevent the model from loading.
- **Cell 11 — dimension check:** The model and database both report **1,024 dimensions**. This confirms their vector sizes agree; it does not by itself prove the vectors were created with identical settings.
- **Cell 13 — example preprocessing:** The question becomes `liquid`, `coverag`, `ratio`, `bank`, `must`, and `maintain`. Common stop words are removed and Porter stemming changes words such as “liquidity” and “coverage.” This must match the preprocessing used when `term_freqs` was created.
- **Cell 14 — preprocessing comparison:** On 200 randomly selected chunks, this notebook's token-frequency dictionary was an exact match only **11.5%** of the time, and token counts matched only **22.5%** of the time. The average Jaccard overlap of the token sets was **0.932** (about 93% shared unique words).

  The notebook calls this “close enough” because it only warns when the set overlap is below 90%. That does **not** mean the counts or tokenization match exactly. BM25 uses both term counts and chunk lengths, so this is a reason to compare the indexing-time preprocessing with `preprocess()` before trusting BM25 scores.
- **Cell 16 — `search functions ready`:** The dense-search, BM25, and fusion functions were defined. This message is just a setup confirmation.
- **Cell 17 — IDF table:** For the example question, rarer terms receive more weight. For example, `coverag` appears in 80 chunks and gets IDF **3.390**, while `bank` appears in 1,037 chunks and gets IDF **0.833**. In everyday terms, a rare word helps distinguish a result more than a word found almost everywhere.

### One-question retrieval example

- **Cell 19 — timed trace:** For “What is the liquidity coverage ratio that banks must maintain?”, the saved run took **237.33 ms** to embed the question, **42.80 ms** for dense SQL, **45.25 ms** for keyword SQL, and **0.20 ms** to combine the results. Total: **325.58 ms**.
- Both search methods returned 50 candidates for this example. They shared **26 chunks**; each also had **24 chunks** the other method did not find. This is why combining rankings can be useful: the methods do not return identical lists.
- The table under the trace shows each final chunk's RRF score and its rank in the dense and keyword lists. **A smaller rank number is better.** `BOTH` means both methods found the chunk. The RRF score is a ranking value, not a probability or confidence percentage. The five fused results are from the liquidity-coverage-ratio document (`NBC054`), and the preview shows the matching passage.
- **Cell 21 — side-by-side top five:** The three columns show that dense and keyword search order results differently. RRF (the hybrid method) combines the rank positions rather than comparing raw scores, because cosine distance and BM25 scores use different scales.
- **Cell 24 — sample chunks:** This prints random rows from the database so you can inspect chunk IDs, pages, document text, and metadata. The examples change when rerun; this is a data-inspection aid, not a quality result.

### Evaluation questions and quality scores

- **Cell 25 — evaluation set:** The hand-written `EVAL_SET` is empty, so the notebook generated 30 synthetic questions. The displayed table is only a preview of the set. Each question is a phrase copied from a chunk, and that chunk's ID is the answer label.
- **Cell 27 — quality table:** The notebook measures the top five results (`k=5`):

  | Method | Hit@5 | MRR@5 | Precision@5 | Recall@5 |
  |---|---:|---:|---:|---:|
  | Dense | 0.633 | 0.532 | 0.127 | 0.633 |
  | Keyword | 0.967 | 0.861 | 0.193 | 0.967 |
  | Hybrid | 0.833 | 0.689 | 0.167 | 0.833 |

  - **Hit@5** asks whether at least one labeled chunk was in the first five. Keyword found one for about **29 of 30** questions; dense found one for about **19 of 30**; hybrid found one for about **25 of 30**.
  - **MRR@5** rewards finding the correct chunk near the top. A first-place result scores 1; a second-place result scores 0.5. Keyword's **0.861** means its correct results tended to rank near the top in this test.
  - **Precision@5** is the fraction of the five returned chunks that match the label. Here each synthetic question has only one labeled chunk, so even finding it gives at most 1/5 precision for that question. These values should not be read as a human judgment that the other results are useless.
  - **Recall@5** is the fraction of labeled chunk IDs found. There is only one labeled ID per synthetic question, so Recall@5 is the same as Hit@5 in this particular test.

  The result that keyword search is strongest is expected for questions copied from the answer chunks. It does not show that keyword search will beat dense or hybrid search on natural-language questions.
- **Cell 28 — quality chart:** This graph presents the same metric comparison visually; it does not add another experiment.
- **Cell 30 — which methods found a labeled chunk:** All three methods found one for **19** questions; keyword and hybrid found one for **6** more; keyword alone found one for **4**; none found one for **1**. The one miss is displayed for inspection. This breakdown explains why keyword has the highest score and why hybrid did not beat keyword on this synthetic set.
- **Cell 31 — top-five overlap:** The average Jaccard overlap is **0.26**. This means the dense and keyword top-five sets are fairly different on average, so they can provide complementary candidates. It does not guarantee that combining them improves relevance; the quality scores show that it did not beat keyword alone for this test.

### Speed and concurrent requests

- **Cell 33 — benchmark setup:** The output `450 timed runs` means 30 questions × 3 methods × 5 repeats. The notebook also performs warm-up runs before recording these measurements.
- **Cell 34 — end-to-end latency:** All values are milliseconds. The mean is the average; **p50** is the middle run; **p95** and **p99** describe slower tail runs; `max` is the slowest observed run.

  | Method | Mean | p50 | p95 | p99 | Max |
  |---|---:|---:|---:|---:|---:|
  | Dense | 265.91 | 250.99 | 337.54 | 386.57 | 407.42 |
  | Keyword | 22.25 | 18.05 | 41.94 | 52.30 | 57.87 |
  | Hybrid | 304.02 | 293.98 | 383.04 | 440.95 | 558.18 |

  Dense includes embedding the question; keyword does not need an embedding. Hybrid does both searches and the embedding, so it is slower overall in this run.
- **Cell 35 — time by stage:** The hybrid average was **201.17 ms** for embedding, **68.84 ms** for dense SQL, **33.78 ms** for keyword SQL, and **0.23 ms** for fusion. The chart estimates that embedding took **66.2%** of hybrid time, dense SQL **22.6%**, keyword SQL **11.1%**, and fusion **0.1%**. So optimizing embedding or reusing embeddings is likely more valuable than optimizing the tiny fusion step.
- **Cell 38 — concurrent database-only test:** The notebook pre-computes embeddings, then sends 60 database-search requests using 1, 2, 4, or 8 workers. Throughput rose from **11.2 QPS** at one worker to **61.2 QPS** at eight. The p50 latency rose from **81.75 ms** to **107.35 ms**, and p95 from **116.80 ms** to **155.88 ms**. This suggests the local database handled more requests as workers increased, with some slower tail requests. It excludes model time and is not a production-capacity guarantee.

### Query plans and vector visualizations

- **Cell 41 — `EXPLAIN ANALYZE`:** This checks the plan PostgreSQL actually chose. For dense retrieval, the output shows `Seq Scan on chunks` followed by a sort: PostgreSQL read all **2,386** rows and selected the best 50. It did **not** use the HNSW index for this measured query; execution took about **12.7 ms**. The BM25 plan also shows a sequential scan, matching 619 rows and filtering out 1,767; it did **not** use the GIN index in this plan, and execution took about **15.0 ms**.

  The indexes exist, but PostgreSQL can choose a sequential scan when the table is small or it estimates that scanning is cheaper. This is not a connection failure. As the table grows, check the plans again; if scans remain unexpectedly expensive, check statistics and index/operator compatibility.
- **Cell 43 — HNSW `ef_search` sweep:** The notebook compares the first 20 evaluation questions against a full-scan result. The reported ANN recall@5 was **1.00** at 10, **0.99** at 40, and **1.00** at 100 and 200. Mean times ranged from about **45–61 ms**. Since the query plan above used a sequential scan rather than HNSW, these numbers do not demonstrate that changing `ef_search` improved an index-backed search; the small timing differences may be noise. Revisit this test after confirming HNSW is used.
- **Cell 45 — PCA preparation:** The notebook loaded 2,386 vectors, each with 1,024 dimensions. PCA compresses them to two drawing axes, but those axes retain only **12.6%** of the total variation (7.8% on the first axis and 4.9% on the second). The resulting picture is therefore a rough illustration, not a faithful map of all vector distances.
- **Cell 46 — vector-space plot and distance table:** The plot shows a random sample of chunks, the question, and the top results from each method. In the accompanying real-space distance table, **smaller cosine distance means closer**. For this one question, the average distance was **0.363** for dense, **0.379** for keyword, and **0.366** for hybrid. This single example is not a quality score; the 2D plot can make points look close or far apart even when their original 1,024-dimensional distances differ.
- **Cell 48 — distance histogram:** This graph compares the question's distance to sampled chunks and marks the top-five cutoff. If the best results sit clearly to the left of the main group, they are more separated from the general sample. The graph is intuition only; it is not a calibrated confidence score.
- **Cells 49–50 — optional UMAP view:** Cell 49 installs the optional `umap-learn` package (the pip upgrade notice is unrelated). Cell 50 successfully draws a UMAP projection. The warnings describe future UMAP layout behavior and the fact that a fixed random seed limits parallel work; they are not execution failures. Like PCA, UMAP is only a visualization and cannot prove retrieval quality.

### Overall reading of this run

1. **The database connection and required schema are working.** The notebook read the chunks and vector data successfully.
2. **The smoke-test scores favor keyword search because the questions copy words from the labeled chunks.** Do not use these numbers to claim keyword search is best for real questions.
3. **The keyword preprocessing check is not an exact match.** The shared vocabulary is high, but token counts differ often. Confirm that query preprocessing matches the code that created `term_freqs`.
4. **Embedding takes most of hybrid's end-to-end time.** The concurrency table measures only the database and should not be compared directly with end-to-end timings.
5. **The indexes are present but were not used in the shown query plans.** The current corpus is small enough that PostgreSQL chose scans. Recheck query plans and the `ef_search` sweep as the corpus grows.
6. **PCA, UMAP, and the distance histogram are explanatory pictures, not proof that a result is correct.**

For a meaningful next evaluation, write real user-style questions, label all relevant chunks (or documents) by hand, verify the indexing/query preprocessing, and then rerun the quality and latency sections. The final report in **Cell 52** simply repeats the saved corpus details, quality scores, timing results, and concurrency table described above.
