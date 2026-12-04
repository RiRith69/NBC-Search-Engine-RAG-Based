# NBC Search Engine

## Project Overview

This repository is a notebook-based search prototype for National Bank of Cambodia (NBC) regulatory documents. It contains document extraction and preprocessing experiments, a dense semantic retrieval workflow, and separate keyword-retrieval notebooks.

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

The diagram shows the implemented notebook paths. The PostgreSQL/pgvector service is configured separately and is not used by the search notebooks.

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
```

The diagrams describe notebook code, not a continuously running system. Users run cells manually, and the notebooks read and write files on Google Drive paths.

## RAG Workflow

1. **Load documents:** The repository contains PDF regulations under `data/LASTEST PRAKAS`. The extraction notebook instead expects PDFs under a Google Drive folder.
2. **Extract pages:** PyMuPDF reads embedded text. Pages with fewer than 30 characters are treated as OCR candidates; Tesseract is configured for English (`eng`) at 300 DPI.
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
- [`docker-compose.yml`](./docker-compose.yml) supports the variables `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`, each with a Compose fallback. The actual `.env` file is ignored and was not read; do not commit credentials.
- The Compose service publishes PostgreSQL on host port `5433` and uses a named volume for its database data.
- No notebook code was found that reads these PostgreSQL variables or connects to this service.

## How to Run the Project

There is no single application entry point, CLI, web server, or local run command. To explore the prototype, open the relevant `.ipynb` in Google Colab, configure its paths to the intended corpus, and execute cells selectively in order.

The Compose file defines a `pgvector_db` service, but it is not part of the notebook search workflow. Its configured bind mount refers to `./sql/init.sql`, which currently exists as a directory rather than a SQL file; database initialization therefore needs attention before relying on that service. No application command connects to it.

## API Endpoints

No HTTP API, route handlers, request/response models, or authentication middleware were found. Search functions such as `semantic_search`, `rank_bm25`, and `boolean_search` run inside notebooks and print or return notebook-level results; they are not API endpoints.

## Document Ingestion Process

[`main.ipynb`](./src/ingestion/main.ipynb) contains PDF extraction and OCR code. It builds per-page JSON containing a document ID, title, source filename, page count, and page text, and also writes a combined JSON output. Cleanup and tokenization logic are provided in additional cells; [`clean-file.ipynb`](./src/ingestion/clean-file.ipynb) handles sequential document IDs.

There is a path mismatch to resolve before running extraction: the notebook lists PDF names from `/content/drive/MyDrive/NBC_PDFs` but later opens each file as `/content/<filename>`. The repository's local PDF folder is not wired into that path. The current cleanup/tokenization workflow is notebook-based rather than a single repeatable ingestion command.

The cleaning regex retains primarily ASCII English characters and lowercases text. Although dense-search examples include a Khmer query and some chunking patterns recognize Khmer article markers, the configured extraction OCR language is English and the cleaner removes non-ASCII Khmer text. Khmer document/query support is therefore not established by the current pipeline.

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
| PDF extraction and OCR | Partially implemented | Notebook code exists; OCR is English-only, paths need manual setup, and local inputs do not match the extraction path. |
| Cleanup and tokenization | Partially implemented | Notebook stages exist, but processing is split across cells and specific files/paths. Khmer characters are removed by cleanup. |
| Document ID assignment | Implemented as a notebook operation | IDs are assigned in filename order, but the operation rewrites JSON files when `DRY_RUN` is false. |
| Chunking | Implemented in notebook experiments | Multiple chunking iterations exist; character lengths and article detection are heuristic. |
| Dense embeddings and Chroma retrieval | Implemented in the notebook prototype | Persistent store, query encoding, metadata filtering, and result printing are coded. Expected record counts in verification cells are hard-coded and may not match the current corpus. |
| BM25 search | Implemented in notebooks | Ranked document retrieval and evaluation helpers exist; relevance labels include drafts and TODOs. |
| Boolean search | Implemented in notebooks | Boolean operators and parsing exist; phrase search is a bonus experiment and has a stop-word limitation. |
| TF-IDF search | Incomplete | No fitting or retrieval stage is present in `NBC_TFIDF_v1.ipynb`. |
| LLM answer generation | Missing | No LLM integration or prompt pipeline was found. |
| API, frontend, auth | Missing | No web application, endpoints, or access-control code was found. |
| PostgreSQL/pgvector integration | Configured but unused | Compose starts a database service, but notebooks use Chroma and no database schema or application connection was found. |
| Automated tests | Missing | Validation and evaluation cells exist in notebooks; no formal test suite or test runner configuration was found. |

## Known Limitations and Static-Inspection Findings

- Notebook code is Colab-oriented and depends on paths and runtime state; there is no packaged local application.
- The extraction notebook's Drive listing path and PDF-open path differ.
- Current corpus counts (78 PDFs versus 77 files in several derived stages) do not match a notebook's saved 78-file output. Dense-search verification also asserts a fixed expected count of 2,386 chunks and 1,024 dimensions; these are notebook expectations, not independently verified guarantees for the current data.
- Dense chunking uses character-based boundaries. Token counts are checked in a notebook, but the pipeline does not automatically re-chunk based on the tokenizer's limit.
- The PDF cleaner strips non-ASCII characters, and OCR is set to English; Khmer coverage is not supported by that path.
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
- **Tesseract or OCR errors:** Install Tesseract and the required language data in the runtime. Current extraction code requests `eng`.
- **Missing Python module:** There is no complete dependency manifest. Check the notebook's imports and setup cells; package versions are not pinned.
- **Model download or memory issues:** Sentence Transformers downloads `BAAI/bge-m3` and encodes the corpus in batches. Confirm the runtime has network access, disk space, and sufficient memory.
- **Unexpected document/chunk count:** Compare the input JSONs, document IDs, chunk file, embeddings, and Chroma collection. Several notebook checks assume fixed corpus sizes.
- **Database service fails during initialization:** Check the `sql/init.sql` bind mount; the current host path is a directory, not the expected SQL file.
- **Unexpected data loss on rerun:** Inspect the Chroma rebuild and ID-renaming cells before executing them; they delete/rewrite data at their configured paths.
