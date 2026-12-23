# NBC Search Engine

## Purpose

This project is a research prototype for searching National Bank of Cambodia (NBC) banking regulations in English. It explores PDF extraction, text cleanup, chunking, dense semantic search, BM25, Boolean search, TF-IDF, PostgreSQL/pgvector, and hybrid retrieval.

It is currently **retrieval-oriented**: the implemented workflows find and rank passages or documents. They do not generate final answers through an LLM.

## Reusable Project Context

Use the following block when continuing this project in another prompt:

> Build on the NBC Search Engine repository: an experimental Python/Jupyter project for English-language NBC regulatory documents. The corpus has 78 PDFs; derived indexed data currently contains 77 document sets and 2,386 dense chunks. Implemented work includes PDF extraction/OCR notebooks, document IDs, cleaning/tokenization, article-aware chunking, BAAI/bge-m3 embeddings, ChromaDB retrieval, BM25 and Boolean search, PostgreSQL/pgvector storage and migration, and hybrid dense+BM25 evaluation. The project has no requirements file, reusable package entry point, HTTP API, frontend, authentication, or LLM answer-generation pipeline. Preserve existing notebook conventions unless the task explicitly requests restructuring. Do not report synthetic or draft relevance results as production-quality evaluation. Preserve document IDs, source filenames, page numbers, and chunk IDs in every retrieval result.

## Current Architecture

```mermaid
flowchart LR
    PDFs[PDF regulations] --> Extract[Extraction and OCR]
    Extract --> Clean[Clean and tokenize]
    Clean --> Chunk[Chunk documents]
    Chunk --> Dense[BAAI/bge-m3 embeddings]
    Dense --> Chroma[ChromaDB]
    Chunk --> BM25[BM25 / Boolean / TF-IDF]
    Dense --> Pg[PostgreSQL + pgvector]
    Query[Search query] --> DenseQuery[Dense retrieval]
    Query --> KeywordQuery[Keyword retrieval]
    DenseQuery --> Chroma
    DenseQuery --> Pg
    KeywordQuery --> BM25
    KeywordQuery --> Pg
    Chroma --> Results[Ranked snippets]
    Pg --> Results
    BM25 --> Results
```

## Repository Layout

```text
docker-compose.yml
hybrid_search_evaluation.ipynb
src/
  ingestion/
    main.ipynb
    clean-file.ipynb
  dense_search/
    dense_vector_search.ipynb
    dense_vector_search_testing.ipynb
    migrate_chroma_to_pgvector.py
    test.py
  keyword_search/
    NBC_BM25*.ipynb
    NBC_BM25_pgvector.ipynb
    NBC_Boolean*.ipynb
    NBC_TFIDF_v1.ipynb
    preprocess.py
data/
  LASTEST PRAKAS/       Source PDFs
  extracted/            Extracted JSON
  cleaned/              Cleaned JSON
  tokenized/            Tokenized JSON
  tokenized_renamed/    Document-ID-renamed JSON
  chunks/               Chunk output
  embeddings/           NumPy embeddings
  vector_store/         Persistent ChromaDB
  inspect_out/          Duplicate/inspection reports
sql/                    Docker initialization directory; currently no SQL file
```

## Implemented

| Area | Status |
|---|---|
| PDF extraction | Implemented in a notebook using PyMuPDF and optional Tesseract OCR |
| OCR | Tesseract supports English and Khmer in the extraction notebook; existing outputs still need to be rebuilt to benefit |
| Cleaning and tokenization | Implemented in notebook stages |
| Document IDs | Sequential `NBC001`–`NBC078` renaming implemented as a notebook operation |
| Chunking | Implemented; 77 files produced 2,386 dense chunks in saved output |
| Dense embeddings | Implemented with `BAAI/bge-m3`, 1,024-dimensional vectors |
| Dense search | Implemented in ChromaDB with optional document-ID and Prakas-number filtering |
| BM25 | Implemented for local JSON and PostgreSQL chunk data |
| Boolean search | Implemented with AND, OR, NOT, parentheses, and phrase experiments |
| Hybrid retrieval | Implemented in a pgvector/BM25 evaluation notebook using RRF fusion |
| PostgreSQL migration | `migrate_chroma_to_pgvector.py` migrates Chroma records to `chunks` |
| Evaluation | Notebook-level timing and relevance experiments exist, but labels are draft or synthetic |
| Docker pgvector | Docker Compose starts pgvector on host port `5433` |

## Current Search Flow

1. Extract PDF text with PyMuPDF.
2. OCR pages with low extracted character counts.
3. Clean and tokenize text.
4. Assign stable document IDs.
5. Split documents into article/sentence/chunk units.
6. Embed chunks with `BAAI/bge-m3`.
7. Store embeddings in ChromaDB and/or PostgreSQL/pgvector.
8. Rank results with dense similarity, BM25, Boolean rules, or hybrid RRF fusion.
9. Return chunk text plus document ID, page, Prakas number, source filename, and score.

Dense retrieval returns passages and metadata; it does not call an LLM or synthesize an answer.

## Data and Database Status

- The local source folder contains 78 PDFs.
- Several extracted, cleaned, and tokenized stages contain 77 JSON files.
- The saved dense chunk workflow reports 77 source documents and 2,386 chunks.
- The migration script validates a 1,024-dimensional embedding.
- The database uses the `chunks` table with `chunk_id`, `document_id`, `prakas_no`, `page_number`, `source_url`, `content`, `embedding`, `length`, and `term_freqs`.
- The `.env` file supplies `DATABASE_URL`; credentials must not be committed.
- `data/` and `.env` are ignored by Git.

## Technology

- Python and Jupyter notebooks
- PyMuPDF and Tesseract OCR
- NLTK, pandas, NumPy, scikit-learn
- Sentence Transformers and `BAAI/bge-m3`
- ChromaDB
- PostgreSQL 16 and pgvector
- Docker Compose

There is no dependency manifest or environment lock file. Notebook cells contain Colab-specific installs and hard-coded Google Drive paths.

## Setup Notes

1. Start Docker infrastructure:
   ```powershell
   docker compose up -d
   ```
2. Create or verify `.env` with:
   ```text
   DATABASE_URL=postgresql://rag_user:rag_password@127.0.0.1:5433/rag_db
   ```
3. Open notebooks in Jupyter or Google Colab.
4. Review and adjust each notebook's input/output paths before running.
5. Run extraction, cleanup, chunking, embedding, and migration stages in a deliberate order.

The Docker setup maps PostgreSQL to port `5433`. The Compose file mounts `sql/init.sql`, but `sql/init.sql` is currently a directory; database initialization needs a real SQL file or migration step.

## Not Yet Implemented

- Reproducible Python environment and pinned dependencies
- Complete TF-IDF fitting and search implementation
- A single end-to-end ingestion command
- Verified relevance judgments and repeatable evaluation
- LLM/provider integration
- Prompt templates and grounded answer synthesis
- Source citation response objects
- REST API or GraphQL API
- Web or chat user interface
- Authentication and authorization
- Automated tests and CI
- Streaming, caching, monitoring, and logging
- Production ingestion scheduling and incremental updates

## Known Limitations

- Notebook execution depends on manual Colab/Drive setup and runtime state.
- PDF and derived-stage counts do not fully agree; reconcile the missing document before production use.
- Source, chunk, OCR, and ID numbering need one authoritative pipeline.
- Re-extract scanned PDFs with the notebook's `eng+khm` OCR configuration, then rerun cleaning and downstream indexing before relying on corrected Khmer text. Existing chunks and embeddings are not updated automatically.
- The hybrid BM25 preprocessor remains English-token oriented; Khmer text can be retained for display and multilingual dense embeddings but needs language-appropriate keyword tokenization for effective lexical search.
- Chunking is character-based and partly heuristic.
- Rebuild and ID-renaming cells can rewrite or delete data.
- BM25, Boolean, and hybrid relevance labels are not consistently verified.
- Hybrid evaluation reports are useful for engineering checks, not as proof of real-world answer quality.
- ChromaDB and pgvector are both used; the project has not selected one authoritative vector store.
- Docker initialization has no valid `init.sql` file.

## Completion Priorities

1. Add a dependency manifest and local configuration.
2. Reconcile all 78 source documents across extracted and derived stages.
3. Replace hard-coded Drive paths with repeatable local/CLI paths.
4. Add an ingestion pipeline and database schema migration.
5. Standardize preprocessing and metadata across all retrieval methods.
6. Create verified human relevance judgments for evaluation.
7. Complete TF-IDF or remove the incomplete notebook.
8. Select ChromaDB or pgvector as the primary vector store.
9. Add retrieval tests, source citation checks, and result integration tests.
10. Add an LLM answer stage only after retrieval is reliable and grounded.
11. Add a thin API and UI once the core pipeline is stable.
