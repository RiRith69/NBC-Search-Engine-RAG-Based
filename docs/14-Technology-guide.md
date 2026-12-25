# 14 · NBC search technology and setup guide

[Project home](../README.md) · [Step-by-step process](13-Project-process.md) · [Architecture diagram](NBC-RAG-Architecture.pdf) · [Current evaluation](evaluation-current/README.md)

Use this guide to locate a feature, understand its dependencies and run a check. The project has three execution environments. **Next.js** runs the browser interface. **FastAPI** runs search and answer verification locally. **Gemini** generates answers through a cloud API. The ingestion notebooks prepare the collection separately.

[Repository map](#1-which-parts-run-together) · [Stack](#2-technology-by-layer) · [Storage and ranking](#3-storage-and-retrieval) · [Setup](#4-configuration-and-startup) · [API examples](#5-exercise-the-api-without-consuming-gemini-quota) · [Tests and diagnostics](#6-tests-evaluation-and-maintenance)

## 1. Which parts run together?

| Area | Role | When it runs |
| --- | --- | --- |
| [frontend](../frontend/) | Next.js web application, local chat history, answer rendering and source links | Web chat |
| [backend/app](../backend/app/) | Python request validation, retrieval, prompting and response checks | Every API request, with branches by intent and settings |
| [RAG/src](../RAG/src/) | Ingestion, keyword search, embedding and hybrid experiments | Offline preparation. The live hybrid adapter also imports the shared keyword preprocessing module. |
| [RAG/data](../RAG/data/) | Source PDFs, JSON exports, vector files and local ChromaDB artifacts | Preparation and inspection. PostgreSQL supplies passages to live hybrid requests. |
| [sample](../sample/) | Four demonstration excerpts | Sample mode |
| [originals](../originals/) | Original BM25 notebook and project briefs | Historical reference |
| [backend/evaluation](../backend/evaluation/) and [docs](./) | Labeled cases, reports, diagrams and saved runs | Testing and analysis |

Some older notes describe an earlier notebook-only prototype. The live web path is defined by [main.py](../backend/app/main.py), [chat.py](../backend/app/services/chat.py) and the configured retrieval adapter. The [RAG research README](../RAG/README.md) is useful for the original experiments.

## 2. Technology by layer

### Interface

Resolved versions below come from [package-lock.json](../frontend/package-lock.json). [package.json](../frontend/package.json) specifies allowed versions, scripts and the Node.js engine requirement.

| Technology | What it does | Where to look |
| --- | --- | --- |
| Next.js 16.5.3, React 19.3.1, TypeScript 5.9.3 | Load the page, maintain UI state and define API types | [page.tsx](../frontend/app/page.tsx), [workspace.tsx](../frontend/components/workspace.tsx), [api.ts](../frontend/lib/api.ts) |
| Tailwind CSS 4.3.5, PostCSS, local shadcn/ui components, Radix Dialog, Lucide | Layout, styles, dialogs, buttons and icons | [Global styles](../frontend/app/globals.css), [UI components](../frontend/components/ui/), [class utilities](../frontend/lib/utils.ts) |
| Fontsource, DM Sans and Source Serif 4 | Local fonts and base page layout | [layout.tsx](../frontend/app/layout.tsx) |
| Browser Fetch API and localStorage | Send HTTP requests, validate responses and restore saved conversations | [API client](../frontend/lib/api.ts), [workspace](../frontend/components/workspace.tsx) |
| React Markdown, remark-gfm, remark-math, rehype-katex and KaTeX | Render paragraphs, tables and formulas. The view skips raw HTML and handles citations separately. | [results.tsx](../frontend/components/results.tsx) |

[Welcome](../frontend/components/welcome.tsx) provides example questions. The [composer](../frontend/components/composer.tsx) supports 1, 3, 5, 10, 20 or 50 passages. The [sidebar](../frontend/components/sidebar.tsx) provides navigation and chat management. The workspace stores turns under `nbc-search:chat-history:v1` in the current browser. It can save full API results, including text the interface hides. Clearing browser storage removes the local copy.

### Python service and model access

| Technology | Purpose | Implementation |
| --- | --- | --- |
| Python, FastAPI and Uvicorn | Serve HTTP, warm the model and configure allowed browser origins | [Application](../backend/app/main.py), [routes](../backend/app/api/routes.py) |
| Pydantic, pydantic-settings and python-dotenv | Validate requests, results, claims and settings | [Schemas](../backend/app/schemas.py), [settings](../backend/app/core/config.py) |
| Unicode normalization, regular expressions and Python sets | Detect social messages, recognized unrelated questions and unsupported language patterns | [Intent rules](../backend/app/services/intent.py) |
| psycopg 3, PostgreSQL and pgvector | Open read-only sessions and search the indexed collection | [Connection](../backend/app/database/connection.py), [hybrid search](../backend/app/services/hybrid.py) |
| Sentence Transformers, PyTorch and NumPy | Load `BAAI/bge-m3`, produce normalized query vectors and validate their dimension | [Hybrid adapter](../backend/app/services/hybrid.py) |
| NLTK Porter stemmer and scikit-learn stop words | Convert text to comparable keyword terms for hybrid BM25 | [Shared tokenizer](../RAG/src/keyword_search/preprocess.py) |
| HTTPX and the Gemini REST API | Send structured generation requests and validate responses without a separate orchestration framework | [Gemini client and prompt](../backend/app/services/gemini.py) |

The [base requirements](../backend/requirements.txt) pin FastAPI, Uvicorn, HTTPX, Pydantic, settings, dotenv, NLTK and psycopg. The hybrid adapter imports additional packages. The inspected Python environment included NumPy 2.3.5, scikit-learn 1.8.0, Sentence Transformers 6.3.0, PyTorch 2.9.1 and the Python pgvector client 0.5.1. These are observed versions, not a complete environment lock.

### Offline preparation and research

| Tool or experiment | What the project contains |
| --- | --- |
| [Ingestion notebooks](../RAG/src/ingestion/) | Jupyter or Colab, PyMuPDF, Pillow, pytesseract, Tesseract OCR, pandas and JSON processing. Some cells depend on Google Drive paths and installed OCR language packs. |
| [Dense search notebooks](../RAG/src/dense_search/) | Article and sentence splitting, embedding, NumPy exports, ChromaDB and search experiments. |
| [Keyword experiments](../RAG/src/keyword_search/) | Boolean retrieval, TF-IDF and BM25 notebooks. The browser has no method selector for switching between these experiments. |
| [Fusion notebook](../RAG/src/rrf_fuse/integrated_rrf_search.ipynb) | Research implementation underlying the hybrid adapter. Check the deployed Python candidate filtering before assuming exact notebook parity. |
| [Hybrid evaluation notebook](../RAG/hybrid_search_evaluation.ipynb) | Exploratory comparisons, synthetic evaluation, concurrency experiments and visualization. The application benchmark uses separate labeled JSON cases. |

The current application uses rules for article selection. Its request path contains no cross-encoder, PageRank, HITS or live website crawler.

## 3. Storage and retrieval

### What PostgreSQL contains

The inspected server reported PostgreSQL 16.10 and pgvector extension 0.8.0. The application queries the `chunks` table. Each row is one retrieval unit.

| Column | Purpose |
| --- | --- |
| `chunk_id` | Unique passage identity used for fusion and evaluation. |
| `document_id`, `prakas_no` | Parent document and optional instrument identifier. OCR can corrupt an identifier. |
| `source_url`, `page_number` | A source filename or URL and the recorded page used for citation construction. |
| `content` | Searchable passage text, sometimes with a generated document prefix. |
| `embedding` | Dense passage vector with 1,024 dimensions in the inspected collection. |
| `term_freqs`, `length` | JSONB term counts and processed token length for BM25. |

The [saved storage measurement](evaluation-current/retrieval/summary.json) lists 23.47 MiB for the database and 15.88 MiB for the chunks relation including indexes. The relation is already part of the database total. PDFs, model weights and other export files live outside that measurement.

The measured index methods list only B-tree. The adapter sets `hnsw.ef_search`, but that setting alone does not create an HNSW vector index. Do not describe the measured run as HNSW-accelerated. The SQL uses pgvector's `<=>` cosine distance operator.

### How the search modes differ

| Server mode | Input and search method | Main dependency |
| --- | --- | --- |
| `sample` | [Four excerpts](../sample/excerpts.json) indexed in memory with [BM25](../backend/app/services/bm25.py) | Base Python packages |
| `local` | A JSON export indexed in memory with the same standalone engine | `CORPUS_PATH` and [the export format](02-Inspection-and-data.md) |
| `hybrid` | BGE-M3, pgvector, SQL BM25 and reciprocal rank fusion | Existing populated PostgreSQL database, hybrid packages, model weights and adapter |

[retrieval.py](../backend/app/services/retrieval.py) selects one mode at startup. A failed hybrid configuration does not silently serve sample answers. A Gemini key is needed for cloud-generated answers in any mode. Search-only calls and preset replies work without a key.

### Ranking and model settings

| Setting | Current value | Interpretation |
| --- | --- | --- |
| Dense and keyword candidate limits | 50 each | Keep all qualifying dense hits up to the limit. Filter BM25 hits to those also found by dense retrieval. |
| Maximum cosine distance | 0.65 | Existing dense filter. Smaller distance means closer vectors. |
| BM25 `k1` and `b` | 1.5 and 0.75 | Control term-frequency saturation and passage-length normalization. |
| RRF constant and weights | 60, with 1.0 per list | Sum reciprocal rank contributions after filtering. |
| Passage limit | Default 5, API range 1–50 | Upper bound on results. Some passages may be excluded from context. |
| Relevance rule | At least half the retained topic terms | [relevance.py](../backend/app/services/relevance.py) uses stems and aliases such as NBC, LCR, CAR, HQLA and KHQR. |
| Context budget | 12,000 characters | [context.py](../backend/app/services/context.py) counts ranked blocks and separators. Provider tokens are measured separately. |
| Gemini model | `gemini-3.1-flash-lite` | Configurable cloud model. The generation request allows up to 6,144 output tokens and ten claims. |
| Claim limits | 1,400 text characters and 1,800 quote characters | Each claim identifies one selected source rank. These are maximums, not answer-length targets. |

**BM25 in plain language.** A term that appears in fewer passages carries more weight. Repetition helps up to a point, and length normalization accounts for longer passages having more opportunities to match. In the hybrid implementation, `N` counts chunks and `df` counts chunks containing a term. The inverse document frequency is `ln(1 + (N - df + 0.5) / (df + 0.5))`. The process caches corpus statistics and document frequencies. Restart the API after replacing a collection to refresh those caches.

**RRF example.** A passage at dense rank 2 and retained keyword rank 3 earns `1/62 + 1/63 ≈ 0.0320`. A dense-only rank 1 earns `1/61 ≈ 0.0164`. Answer requests can then promote a more direct article through [evidence.py](../backend/app/services/evidence.py). A rank can change without changing the stored vectors.

## 4. Configuration and startup

Use a working Python environment if the project is already configured. For a new environment, the following PowerShell commands start from the repository root. The [Windows launcher](../Start-Windows.cmd) installs only the base Python requirements. A fresh hybrid environment needs the extra packages shown below.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install numpy pgvector scikit-learn sentence-transformers
```

Sentence Transformers uses PyTorch. The first model load needs access to the model weights or an existing local cache. The successful evaluation used Python 3.13.7 and CPU inference. The root setup instructions also describe Python 3.12.

### Settings to check

Use [the backend example](../backend/.env.example) and [the frontend example](../frontend/.env.example) for reference. Preserve existing local settings. Process environment variables can override backend file values.

| Variable | Location | Use |
| --- | --- | --- |
| `SEARCH_MODE` | `backend/.env` | Defaults to `sample`. The inspected project uses `hybrid`. |
| `HYBRID_ENTRYPOINT` | Backend | `app.services.hybrid:search` enables the built-in adapter and its answer-specific article lookup. |
| `DATABASE_URL` | Backend only | Connection to an existing populated database. Use a restricted login. |
| `CORPUS_PATH` | Backend | A path relative to `backend` or an absolute JSON path for local mode. |
| `GEMINI_API_KEY` and `GEMINI_MODEL` | Backend only | Google credential and model configuration. Keep keys out of browser settings, reports and source control. |
| `CORS_ORIGINS` | Backend | Comma-separated browser origins. Defaults include localhost and 127.0.0.1 on port 3000. |
| `NEXT_PUBLIC_API_BASE` | `frontend/.env.local` | Public API origin, default `http://127.0.0.1:8000`. The client appends `/api/v1`. |

**Existing database versus a fresh rebuild.** [Docker Compose](../RAG/docker-compose.yml) describes a pgvector image, persistent volume and host port 5433 mapped to 5432. In this checkout, `RAG/sql/init.sql` is an empty directory even though Compose references it as an initialization script. The checkout does not establish a reproducible database bootstrap. The [migration script](../RAG/src/dense_search/migrate_chroma_to_pgvector.py) also uses a machine-specific Chroma path, a separate environment lookup and insert-or-update batches. Do not use it as a startup command against the working database. See [database safety](07-Database-safety.md).

### Run the two servers

In the first terminal, from `backend` with the environment above, run the API.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal from the project root, start the browser application. Use Node.js 22 or 24 as described in the project README. Run `npm ci` for a fresh install. If dependencies are already installed, use `npm run dev` directly from `frontend`.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open [the application](http://127.0.0.1:3000), [health endpoint](http://127.0.0.1:8000/api/v1/health) or [interactive API documentation](http://127.0.0.1:8000/docs). Stop each server with Ctrl+C. A successful hybrid health check reports `mode=hybrid`, `database=connected`, `pgvector=true` and `search_available=true`. This checks the adapter and database connection. It does not validate a Gemini key or every indexed row.

## 5. Exercise the API without consuming Gemini quota

Run this in PowerShell while the backend is running. The first request checks intent routing. The second retrieves passages and shows which ranks would fit the context budget in retrieval-only mode.

```powershell
$api = 'http://127.0.0.1:8000/api/v1'
Invoke-RestMethod -Uri "$api/health"

$greeting = @{ query = 'HELLO!!!' } | ConvertTo-Json
Invoke-RestMethod -Uri "$api/search" -Method Post -ContentType 'application/json' -Body $greeting

$body = @{
    query = 'What is the definition of operational risk?'
    top_k = 5
    include_context = $true
    generate_answer = $false
} | ConvertTo-Json
$response = Invoke-RestMethod -Uri "$api/search" -Method Post -ContentType 'application/json' -Body $body
$response.results | Select-Object rank, chunk_id, page_number
$response.context.source_ranks
```

For a live answer test, switch `generate_answer` to `$true` and resend the request with public content. That option also enables additional article selection in the built-in hybrid adapter. The website sets it automatically. `include_context` controls whether the prepared context is returned in the API response. A generated answer can use context internally even when this flag is false.

In the local check, the greeting returned `intent=greeting` with zero results. The retrieval-only request returned five passages, including `NBC069_p2_c6` at rank 2. All five ranks appeared in the prepared context. These values depend on the indexed collection.

| Field | Meaning |
| --- | --- |
| `intent` and `message` | Intent route and any predefined or no-results reply. |
| `results` and `total_results` | Ranked source records and their count. They can include passages excluded from the model context. |
| `context.source_ranks` | Ranks selected for generation or inspection, if context is returned. |
| `answer_status` | `answered`, `insufficient_evidence` or `unavailable` when applicable. Preset replies, no-results and search-only responses may omit it. |
| `answer` | Generated claims, each with `text`, `source_rank`, `quote` and an optional `section`. |

The client uses a 10-second health timeout and a 90-second search timeout. The Gemini client sets a 5-second connection timeout and uses a 55-second budget to decide request timeouts and whether one evidence-mismatch retry fits. It does not automatically retry every provider error.

The [schema](../backend/app/schemas.py) and [view](../frontend/components/results.tsx) limit direct source links to HTTPS on `nbc.gov.kh`, `www.nbc.gov.kh` and `web.nbc.gov.kh`. The application can display a source label without a link if no approved URL is available. Use only public questions and public passages with the configured cloud service.

## 6. Tests, evaluation and maintenance

Run backend checks from `backend`. The offline review command reuses the saved results. It makes no cloud request.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m app.evaluate --mode hybrid --split test --top-k 5
.\.venv\Scripts\python.exe -m app.benchmark_answers --output ../docs/evaluation-current --review ../docs/evaluation-current/review.json
```

From `frontend`, run `npm run typecheck` and `npm run build`. [Playwright](../frontend/playwright.config.ts) normally starts that production build on port 3000. Use a free port or explicitly choose a running server with `PLAYWRIGHT_REUSE_SERVER=1`. Install Chromium with `npx playwright install chromium` or point `CHROMIUM_PATH` to a compatible local executable. Run `npm test`. The optional `TEST_SAMPLE_API=1` test expects a sample-mode API. See [browser tests](../frontend/tests/search.spec.ts).

| Task | Tool |
| --- | --- |
| Test routes, intents, evidence, ranking and provider responses with fixtures | [pytest suite](../backend/tests/) |
| Compare an exported notebook result with the running API | [compare.py](../backend/app/compare.py), which requires an independent baseline export |
| Score ranked IDs before checks, after checks and in prepared context | [evaluate.py](../backend/app/evaluate.py) |
| Measure repeated retrieval latency and resource use | [benchmark.py](../backend/app/benchmark.py) and [benchmark_resources.py](../backend/app/benchmark_resources.py) using psutil and optional Windows pywin32 counters |
| Compare retrieval alone with generated answers on the same questions | [benchmark_answers.py](../backend/app/benchmark_answers.py) with live Gemini quota for a new run |
| Compare two saved and reviewed Gemini runs | [compare_answers.py](../backend/app/compare_answers.py) |

The [evaluation guide](evaluation-current/README.md) includes fresh-run commands and measurement boundaries. Keep each run separate and review generated claims again whenever the output changes. The local sampler cannot measure Google's hardware.

### Common symptoms

| Symptom | Check first |
| --- | --- |
| The app shows four passages or sample mode | Check `SEARCH_MODE` and which Python process is serving port 8000. |
| Hybrid health reports unavailable | Check adapter imports, database access and pgvector. The service does not create missing tables. |
| HTTP 422, 503 or 502 | Check payload validation, collection availability or retrieval errors respectively. |
| The correct PDF appears but the answer is missing | Inspect the relevant article, selected ranks, numeric evidence and `answer_status`. |
| A response cites the wrong page | Check OCR, article boundaries, the recorded starting page and source filename against the PDF. |
| A correct answer is missing from an old chat | Existing turns are saved snapshots. Submit a new question to run the current pipeline. |

The most useful next checks are to reconcile the unindexed PDF, verify OCR and page references, document a clean database rebuild and evaluate on independently labeled questions. The [process walkthrough](13-Project-process.md) explains where each check belongs.
