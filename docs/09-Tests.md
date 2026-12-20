# 09 · Test results and reproduction

A clean extraction was checked on Linux with Python 3.12 and Node.js 24. All tests below used the supplied project files. No test contacted the user's PostgreSQL server.

| Check | Result | What was tested |
| --- | --- | --- |
| Backend pytest | 24 passed | Four sample questions, validation, token cleaning, empty results, local data, metadata, error handling, CORS, read-only guard and hybrid adapter with test doubles |
| Frontend typecheck and production build | Passed | Strict TypeScript and Next.js build |
| Playwright with mocked REST responses | 6 passed | Welcome screen, keyboard behavior, loading, retry, empty state, history, settings, missing metadata and long text on mobile |
| Browser to FastAPI integration | 1 passed | Actual BM25 sample search and original PDF page link |
| Original PostgreSQL, BGE-M3 and RRF | Pending | Original project files and database access required |
| Windows batch launcher | Pending | No Windows runtime in the verification environment |

Backend tests emitted one deprecation warning for Starlette's HTTPX test client. Chromium was run via an externally installed executable using `CHROMIUM_PATH`. No browser binary is bundled.

## Backend

In `backend` use the same Python environment as the app. The Windows commands below use the local interpreter. On Unix use `.venv/bin/python` instead.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Frontend

Stop any existing frontend on port 3000. Playwright starts the production build. From `frontend` run the following after `npm ci`.

```bash
npm run typecheck
npm run build
npx playwright install chromium
npm test
```

The default command runs six mocked tests. If the browser download is unavailable, set `CHROMIUM_PATH` to an installed Chromium executable. To include the seventh test, run the sample API on port 8000 and use the following PowerShell commands.

```powershell
$env:TEST_SAMPLE_API = "1"
npm test
```

On Unix use `TEST_SAMPLE_API=1 npm test`.

## Compare with the original notebook

Export a private JSON array from the original hybrid evaluation. Each case must contain `query`, `top_k` and `results`. Each result must have its one-based `rank` plus the actual source fields under the [API names](06-Search-API.md). Use exact, unrounded scores. Include representative questions, a no-match query and any known tied rankings.

With the hybrid API running locally and your virtual environment active, run this command from `backend`.

```bash
python -m app.compare private-data/baseline.json
```

The checker compares each response with the baseline, including order, text, metadata and scores. It rejects standalone modes. A failure reports the case number without printing private text. This comparison still requires your baseline and your live project.
