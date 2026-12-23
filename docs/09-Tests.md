# 09 · Test results and reproduction

The earlier release baseline was checked on Linux with Python 3.12 and Node.js 24. Current changes were tested in the Windows workspace. Automated tests use TestClient fixtures and mocked browser responses; one manual search used the configured read-only hybrid API.

| Check | Result | What was tested |
| --- | --- | --- |
| Backend pytest | 35 passed | Includes startup warmup, greeting-only input, current/legacy PDF URLs, dense cutoff and the existing API tests |
| Frontend typecheck | Passed | Strict TypeScript check |
| Playwright with mocked REST responses | 7 passed, 1 skipped | Includes history persistence across reloads, citation links, loading, retry, settings and mobile layout |
| Production build | Not run | Reused the already-running workspace Next.js server for browser tests |
| Live hybrid API check | Before the fix, `hello` returned five unrelated, unreadable passages in 652 ms | Confirms the greeting false-positive and existing OCR corruption; restart the backend to verify the updated behavior |
| OCR corpus rebuild | Pending | Existing extracted JSON and database chunks need re-OCR and re-indexing; no local Tesseract executable is installed |
| Document ID/source reconciliation | Pending | The tested operational-risk PDF has different IDs across extracted, cleaned, renamed, and database records; the filename link is safer than treating its current ID as authoritative |
| Original PostgreSQL, BGE-M3 and RRF | Pending | Original project files and database access required |
| Windows batch launcher | Pending | The launcher itself was not tested |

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

The default command runs the mocked tests. If the browser download is unavailable, set `CHROMIUM_PATH` to an installed Chromium executable. To include the optional sample API integration, run the sample API on port 8000 and use the following PowerShell commands.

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
