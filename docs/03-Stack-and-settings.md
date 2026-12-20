# 03 · Stack and settings

The frontend uses Next.js App Router, TypeScript, React, Tailwind CSS, locally maintained shadcn/ui components, Radix primitives and Lucide React. DM Sans and Source Serif 4 are served locally through Fontsource. The [lockfile](../frontend/package-lock.json) records resolved package versions.

The backend uses Python, FastAPI, Pydantic, psycopg 3, Uvicorn and NLTK's Porter stemmer. It requires no additional NLTK model downloads. The small read-only connection module uses psycopg directly. See [runtime requirements](../backend/requirements.txt).

| Setting | Where it belongs | Purpose |
| --- | --- | --- |
| `SEARCH_MODE` | backend/.env | `sample`, `local` or `hybrid` |
| `CORPUS_PATH` | backend/.env | Local JSON export, relative to backend or absolute |
| `CORS_ORIGINS` | backend/.env | Comma-separated exact origins, no wildcard |
| `DATABASE_URL` | backend/.env only | Existing PostgreSQL connection with a restricted login |
| `HYBRID_ENTRYPOINT` | backend/.env only | Reviewed importable Python function in `module:function` form |
| `NEXT_PUBLIC_API_BASE` | frontend/.env.local | Public API origin without `/api/v1` |

The examples in both folders contain no secrets. Process environment variables take priority over backend file values. The default browser origins use port 3000 on localhost and 127.0.0.1. Database access is disabled in both standalone modes.
