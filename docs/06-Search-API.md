# 06 · Search API

Open [the interactive API](http://127.0.0.1:8000/docs) while FastAPI is running. The client communicates with the server through JSON.

## POST /api/v1/search

```json
{
  "query": "loan classification",
  "top_k": 5
}
```

Ask in English. The query must contain a letter or number and may contain up to 2,000 characters. The API accepts integer limits from 1 to 50. Five is the default. The optional booleans `include_context` and `generate_answer` both default to false.

The response retains the original `query`, `mode`, ordered `results` and `total_results`, the count returned in this response. The `intent` field distinguishes the following cases.

| Intent | Response |
| --- | --- |
| `greeting`, `gratitude`, `acknowledgment`, `farewell`, `out_of_scope` | Preset `message`, empty `results` and zero count. No retrieval runs. |
| `unsupported_language` | English-only notice, empty results and zero count. No retrieval runs. |
| `search` with matches | Ranked passages and citations. The response omits `message`. |
| `search` without matches | A `message` suggesting a different keyword, empty `results` and zero count. |

For example, “Hi, what is Bakong?” runs a search. “Hi hello” receives a greeting. The same endpoint handles both. Empty or whitespace-only queries still return HTTP 422.

The language check rejects non-Latin letters, including mixed-script input, and recognizes a limited set of non-English openings in Latin script. English acronyms, accented names and document numbers remain searchable. Other Latin-script languages can pass this heuristic.

| Result field | Meaning |
| --- | --- |
| `rank` | Positive rank in retrieval order. If the adapter supplies no rank, the service numbers the returned order starting at one. |
| `chunk_text` | Verbatim, nonempty source text |
| `chunk_id`, `document_id`, `document_title` | Supplied identifiers and title |
| `page_number`, `prakas_no` | Original page reference and Prakas number |
| `source_filename`, `source_url` | Source file and optional HTTPS link to an allowed NBC host |
| `rrf_score` | Finite numeric value supplied by hybrid retrieval, never a percentage |

Each source needs a title, ID or filename. Optional missing fields are omitted. Only the NBC root, www and web hosts are accepted for links. Use public document URLs without access tokens. Never supply file paths or connection details as citation labels. In hybrid mode, a stored PDF filename is linked using NBC's current English Prakas download path (`/files/legislation/prakas/latest/en/`). This uses the filename on the retrieved chunk; it is not an authoritative `document_id` mapping. Reconcile database IDs and filenames before relying on ID labels. URLs from the old `/download_files/legislation/prakas_eng/` path are rewritten to the current path. Stored current URLs take precedence. The official catalog is [NBC Prakas](https://www.nbc.gov.kh/en/legislation/prakas-new).

Hybrid mode preloads BGE-M3 during API startup. The first startup may take longer while the model is downloaded and initialized.

### Relevance checks

The handler removes question words and checks each passage and its source metadata for at least half of the distinct topic terms. It uses word stems and selected abbreviations such as LCR. Generic words like “bank” and “loan” are insufficient when more specific terms are present. Direct Bakong and KHQR lookups require a matching product name. With no supporting matches the response keeps `intent: search` and returns the no-match message.

When any passage passes the check, the browser receives the original result list. The evidence subset is used for prepared context. Shared terms can still describe different subjects. Synonyms and OCR errors can hide good matches. See the [evaluation results](09-Tests.md#retrieval-evaluation).

Sample and local BM25 return positive-scoring term matches. The existing hybrid adapter drops chunks whose cosine distance exceeds `0.65`, then limits BM25 contributions to the remaining candidates. A nonempty result can still be irrelevant. RRF depends on the ranks in each candidate list. With the current weights and `k=60`, a first-place dense-only hit scores `1/61` regardless of its distance.

### Prepared context

To inspect evidence, run the following in PowerShell with the API running.

```powershell
$result = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/search -ContentType application/json -Body '{"query":"What is the liquidity coverage ratio?","top_k":5,"include_context":true}'
$result.context
$result.results | Where-Object { $_.rank -in $result.context.source_ranks }
```

`context.text` contains the selected evidence labeled by rank. Generated hybrid requests can use [reviewed OCR corrections](../backend/app/services/reviewed_sources.json) and reranked articles from the evidence selection step. Direct retrieval retains the original text and ordering. For example, `[3]` refers to the result with `rank` equal to 3, whose metadata provides the original citation. `context.source_ranks` lists the included references. The builder ignores case and whitespace when detecting duplicate text and keeps the first copy that fits. The 12,000-character budget counts labels and separators. A passage that would overflow the budget is skipped intact. The API omits context for preset replies, no matches or when no complete passage fits.

### Optional Gemini answer

Set `generate_answer` to true to send the question and selected passages to Gemini. Use public information only. Set `include_context` independently to inspect the evidence. [See the full example](10-Future-LLM.md). A request with matches retains the original ranked results in all three cases.

| `answer_status` | Meaning |
| --- | --- |
| `answered` | `answer` contains up to ten objects with optional `section` headings. Each has `text`, a numeric `source_rank` matching a result, and a supporting `quote`. |
| `insufficient_evidence` | No whole passage fits the budget or the model declined to answer. |
| `unavailable` | Missing configuration, provider failure or invalid output. |

Only `answered` includes `answer`. Requests without generation, preset replies and searches with no relevant results omit both fields. A generation failure preserves a successful search with HTTP 200.

**Errors.** HTTP 422 indicates invalid input. HTTP 503 means a required resource is unavailable. HTTP 502 indicates a retrieval failure or invalid result contract. Raw exceptions stay out of responses.

## GET /api/v1/health

Check `api`, `mode`, `database`, `pgvector`, `search_available` and `indexed_passages`. A successful health response indicates that the API process is running. Check the individual fields before claiming retrieval is ready. For example, `database=not_used` is expected during a sample search.

## Connecting the existing implementation

Follow [the inspection guide](07-Database-safety.md) first. Place your reviewed wrapper in an importable Python module. Set `HYBRID_ENTRYPOINT` to its module and callable name separated by a colon. The server calls it with the keyword arguments `query`, `top_k` and `connection`. The connection is a psycopg 3 connection with dictionary rows and a read-only transaction.

The wrapper must use the supplied connection and return an iterable of mappings with the fields above, in original rank order. It must not open a second connection, write data, change transaction settings, run notebooks, re-embed documents or re-rank results. Do not configure a module that performs work on import beyond safe initialization. The adapter is trusted Python code, so review it before enabling it.

Reuse the original BGE-M3 query encoder, dense query, BM25 processor, fusion and result limits. Map existing fields only after seeing their names and types. The service rejects out-of-order ranks and excessive result counts. Verify ties and scoring against a notebook export as described in [testing](09-Tests.md).

## Conversations

The UI stores chat threads and retrieved passages in browser local storage. This persists across reloads on the same browser profile and device, but it is not account-synced or stored by the API. No conversation endpoints or database tables are added. Add authenticated conversation APIs only if cross-device or multi-user history is required.
