# 09 · Test results and reproduction

Intent routing was checked on Windows with Python 3.13 and Node.js 22. The automated backend suite uses isolated collections and mocks. The browser suite includes a sample API integration. A separate read-only check used the configured hybrid collection.

| Check | Result | What was tested |
| --- | --- | --- |
| Backend pytest | 167 passed | English replies, retrieval, answer scoring, evidence selection, corrected OCR, structured paragraphs, citation anchors, numeric checks, failures and run comparison |
| Frontend typecheck | Passed | Strict TypeScript check |
| Playwright | 13 passed | Twelve mocked tests including headings, tables, math, direct links, duplicate citations, hidden text, saved chats and failures, plus one real sample API test |
| Production build | Passed | Next.js production build with webpack |
| Hybrid evaluation | 46 queries | Development, validation and test sets evaluated against the local read-only collection |
| OCR corpus rebuild | Pending | Existing extracted JSON and database chunks need re-OCR and re-indexing; no local Tesseract executable is installed |
| Document ID/source reconciliation | Pending | The tested operational-risk PDF has different IDs across extracted, cleaned, renamed, and database records; the filename link is safer than treating its current ID as authoritative |
| Exact notebook parity | Pending | Requires a reviewed baseline export for comparison |
| Windows batch launcher | Pending | The launcher itself was not tested |

The backend suite emitted a pytest-asyncio deprecation warning. Playwright used the installed Chrome executable via `CHROMIUM_PATH`.

## Live Gemini checks

The automated suites use mocks for Google. Separate manual checks used the configured key, `gemini-3.1-flash-lite` and public NBC documents. Follow the [prompt walkthrough](10-Future-LLM.md) to repeat them.

- Sample search for “What is the basis for loan classification?” produced an answer about repayment capacity with a matching quote from `43.pdf`, page 3.
- A live Chrome check asked “What are the requirements for commercial bank licensing in Cambodia?” The hybrid backend returned five hits. The UI showed two generated statements and two direct NBC PDF links matching the cited results. No passage cards appeared. This verifies presentation and link mapping only.
- The public sample lacks a ratio value for “What is the minimum liquidity coverage ratio required for banks?” A regression test confirms that the sample still skips Gemini when evidence is missing.
- In hybrid mode, the same question previously missed Article 4 because the passage uses “at least”. After the change, a live Chrome check with five passages ranked `NBC054_p2_c7` first. The browser showed 100% from 1 January 2020 with an inline citation and a source link to page 2. The live API also answered “What is the minimum LCR?” with one passage. The automated tests use different percentages to check that the value comes from the passage.
- Hybrid search for “What is the definition of operational risk?” cited rank 2, `NBC069_p2_c6` on page 2, including the legal risk inclusion and the strategic and reputational risk exclusions. All five ranked results were identical with generation on and off. One warm, in-process FastAPI request including retrieval and Gemini took 2.91 seconds.

These are functional checks. See the [paired test report](post-llm/README.md) for latency, resource use and the provisional answer-quality review. The retrieval metrics below do not measure the accuracy of generated answers.

## Retrieval evaluation

From `backend`, run the sample check without a database. The three hybrid commands use the configured adapter, BGE-M3 and a read-only connection. Each run retrieves once per question and compares the raw results, the API's decision to show results and the prepared context.

```powershell
python -m app.evaluate --mode sample
python -m app.evaluate --mode hybrid
python -m app.evaluate --mode hybrid --split validation
python -m app.evaluate --mode hybrid --split test
```

The [datasets](../backend/evaluation) label known supporting chunk IDs or sample filenames. An empty list means no supporting passage was identified in this collection. These are small project-specific judgments based on the indexed text. Other passages could also be relevant. Recheck labels after re-indexing or changing the collection.

| Set | Questions | Answerable with a labeled hit in context | False matches before → after | Precision@5 | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sample | 9 | 4/4 | 1 → 0 of 5 | 0.2000 | 1.0000 | 1.0000 |
| Hybrid development | 22 | 12/12 | 10 → 0 of 10 | 0.3333 | 0.9583 | 0.8611 |
| Hybrid validation | 12 | 6/6 | 6 → 0 of 6 | 0.2000 | 1.0000 | 0.9167 |
| Hybrid test | 12 | 5/6 | 6 → 1 of 6 | 0.1667 | 0.8333 | 0.8333 |

The three ranking metrics average over answerable questions only. Precision divides the number of distinct labeled matches by five, including unused slots. Recall divides it by the number of labeled passages. MRR uses the reciprocal of the first labeled match's position, or zero on a miss. The table reports prepared context. These ranking metrics were unchanged from raw search in this run. False matches count unanswerable questions that produced any result.

**How the rule was chosen.** In the 2,386-chunk hybrid collection, “What is Bakong?” and the nonsense query `zyxwvutsrqp` both scored 0.016393 at rank one despite having no supporting text. The existing dense filter and RRF were left alone. A single shared word admitted four of six unsupported validation questions. After removing extra filler words we compared coverage of one third, half, two thirds and all topic terms. Half retained all 12 development hits and rejected all six unsupported validation questions. Two thirds lost two development hits. This setting should be re-evaluated on a larger independent collection.

**What still fails.** The held-out test asked what a trading book includes. The desired definition (`NBC051_p2_c6`) was absent from the raw top five. The other failure involved a hotel discount on a credit card. A passage mentioned credit cards without establishing a discount. Keyword overlap helps screen results but cannot establish that a passage answers a question.

## Backend

In `backend` use the same Python environment as the app. The existing hybrid tests also import NumPy, pgvector and scikit-learn. Include them when preparing a fresh test environment. The Windows commands below use the local interpreter. On Unix use `.venv/bin/python` instead.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt numpy pgvector scikit-learn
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
