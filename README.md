# NBC Search Engine

Start with the [step-by-step project walkthrough](docs/13-Project-process.md) to follow a question from PDF to citation. Use the [technology and setup guide](docs/14-Technology-guide.md) to find the responsible files, dependencies and settings. The [current evaluation](docs/evaluation-current/README.md) compares retrieval alone with the full answer workflow.

Ask an English question about National Bank of Cambodia documents. The chat displays a structured Gemini answer with direct citations. See [Gemini setup](docs/10-Future-LLM.md), [the original generation benchmark](docs/post-llm/README.md) and [the answer optimization comparison](docs/optimized/README.md).

**Start in sample mode.** The included BM25 engine searches four historical excerpts. Chat answers require `GEMINI_API_KEY` in `backend/.env`. The retrieval-only API works without a key. Chat sends the question and selected evidence to Google. Use only public questions and public collections. Verify answers against current regulations.

## Quick start on Windows

1. Extract the entire ZIP into a new folder. Keep `backend`, `frontend` and `sample` together. Do not extract it over your existing project.
2. Install Python 3.12 and Node.js 22 or 24 with npm. The first run needs internet access to install packages.
3. Double-click `Start-Windows.cmd`. Keep the two terminal windows open. The launcher uses a project-local Python environment and installs frontend dependencies.
4. Once Next.js is ready, open [the search page](http://127.0.0.1:3000). Ask “What is the basis for loan classification?” In sample mode, check the answer using the link to page 3 of `43.pdf` under **Sources**.
5. Stop both servers with Ctrl+C in each window.

The launcher is optional. It uses your current backend configuration if you already created `backend/.env`. To explicitly choose the sample, set `SEARCH_MODE=sample`. Never put database credentials in the frontend.

## Manual startup

From the extracted project root, open two terminals. These are Windows PowerShell commands.

**Terminal 1 runs the API.**

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS or Linux run these commands in the first terminal instead.

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 runs the interface on all platforms.**

```bash
cd frontend
npm ci
npm run dev
```

When dependencies are installed, repeat just the server commands to restart. For a production-style local check, stop the development server, then run `npm run build` followed by `npm run start` inside `frontend`.

| Local endpoint | Purpose |
| --- | --- |
| [Search](http://127.0.0.1:3000) | Next.js interface |
| [Health](http://127.0.0.1:8000/api/v1/health) | Active mode, API and database status |
| [API docs](http://127.0.0.1:8000/docs) | Test the POST search operation interactively |

If a port is busy, close the earlier server. To change ports, update `CORS_ORIGINS` in `backend/.env` and `NEXT_PUBLIC_API_BASE` in `frontend/.env.local` to match your server addresses. Restart both apps and rebuild a production frontend after changing its public address.

## Three collections

| SEARCH_MODE | Searches | Setup |
| --- | --- | --- |
| `sample` | Four quoted excerpts in `sample/excerpts.json` | Default, works after installation |
| `local` | Your own exported passages using the notebook BM25 functions | See [local JSON](docs/02-Inspection-and-data.md) |
| `hybrid` | Your existing model, pgvector query, BM25 and RRF through a Python adapter | Requires the original retrieval code, inspected schema and a read-only login. See [integration](docs/06-Search-API.md) and [safety](docs/07-Database-safety.md) |

The hybrid adapter uses the configured read-only connection and local embedding model. See the [hybrid test report](docs/09-Tests.md) for verification and remaining limits.

## Project structure

- `backend/app` holds FastAPI routes, validation, the BM25 functions, the adapter and a read-only database module.
- `frontend` contains the Next.js App Router, TypeScript, React, Tailwind, shadcn/ui components, Lucide icons and fetch client.
- `backend/tests` and `frontend/tests` contain automated tests. See [test instructions](docs/09-Tests.md).
- `RAG` contains the document preparation notebooks, data exports, migration tools and the shared keyword preprocessing module used by hybrid search.
- `originals` preserves the BM25 notebook and the two supplied prompt formats. No notebook execution is required.
- `sample` contains the small demonstration corpus. See the [source register](docs/12-Delivery-and-sources.md).
- `docs` covers the 12 numbered sections in your brief. Section 11 tracks its five development stages.

## Documentation

| Section | Included work |
| --- | --- |
| [01 · Scope](docs/01-Scope.md) | User goal and boundaries |
| [02 · Inspection](docs/02-Inspection-and-data.md) | Reused notebook functions, missing inputs, local corpus format |
| [03 · Stack](docs/03-Stack-and-settings.md) | Versions, configuration and dependency boundaries |
| [04 · Architecture](docs/04-Architecture.md) | How the request reaches the source documents |
| [05 · Interface](docs/05-Interface.md) | Search, history, citations and mobile controls |
| [06 · API](docs/06-Search-API.md) | Search, health, response fields and hybrid contract |
| [07 · Database](docs/07-Database-safety.md) | Read-only inspection and integration checks |
| [08 · Code](docs/08-Code-map.md) | Where to make changes and what to preserve |
| [09 · Tests](docs/09-Tests.md) | Test commands, results and limits |
| [10 · Gemini answers](docs/10-Future-LLM.md) | Setup, prompt, citation checks and troubleshooting |
| [11 · Workflow](docs/11-Development-stages.md) | Status of the five requested stages |
| [12 · Delivery](docs/12-Delivery-and-sources.md) | Original sources, remaining inputs and verification checklist |
| [13 · Project process](docs/13-Project-process.md) | Document preparation, live queries, worked example and evaluation |
| [14 · Technology guide](docs/14-Technology-guide.md) | Components, versions, data contracts, configuration, tests and troubleshooting |
