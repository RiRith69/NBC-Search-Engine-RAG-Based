# 06 · Search API

Open [the interactive API](http://127.0.0.1:8000/docs) while FastAPI is running. The client communicates with the server through JSON.

## POST /api/v1/search

```json
{
  "query": "loan classification",
  "top_k": 5
}
```

The query must contain a non-space character and may contain up to 2,000 characters. The web API accepts integer limits from 1 to 50. Five is the default. These are interface limits. Confirm them against the original retrieval workflow before using hybrid mode. They do not specify internal candidate counts, model settings or fusion parameters.

The response contains the original `query`, `mode`, ordered `results` and `total_results`, the count returned in this response. A zero count is a valid result.

| Result field | Meaning |
| --- | --- |
| `rank` | Positive rank in retrieval order. If the adapter supplies no rank, the service numbers the returned order starting at one. |
| `chunk_text` | Verbatim, nonempty source text |
| `chunk_id`, `document_id`, `document_title` | Supplied identifiers and title |
| `page_number`, `prakas_no` | Original page reference and Prakas number |
| `source_filename`, `source_url` | Source file and optional HTTPS link to an allowed NBC host |
| `rrf_score` | Finite numeric value supplied by hybrid retrieval, never a percentage |

Each source needs a title, ID or filename. Optional missing fields are omitted. Only the NBC root, www and web hosts are accepted for links. Use public document URLs without access tokens. Never supply file paths or connection details as citation labels.

**Errors.** HTTP 422 indicates invalid input. HTTP 503 means a required resource is unavailable. HTTP 502 indicates a retrieval failure or invalid result contract. Raw exceptions stay out of responses.

## GET /api/v1/health

Check `api`, `mode`, `database`, `pgvector`, `search_available` and `indexed_passages`. A successful health response indicates that the API process is running. Check the individual fields before claiming retrieval is ready. For example, `database=not_used` is expected during a sample search.

## Connecting the existing implementation

Follow [the inspection guide](07-Database-safety.md) first. Place your reviewed wrapper in an importable Python module. Set `HYBRID_ENTRYPOINT` to its module and callable name separated by a colon. The server calls it with the keyword arguments `query`, `top_k` and `connection`. The connection is a psycopg 3 connection with dictionary rows and a read-only transaction.

The wrapper must use the supplied connection and return an iterable of mappings with the fields above, in original rank order. It must not open a second connection, write data, change transaction settings, run notebooks, re-embed documents or re-rank results. Do not configure a module that performs work on import beyond safe initialization. The adapter is trusted Python code, so review it before enabling it.

Reuse the original BGE-M3 query encoder, dense query, BM25 processor, fusion and result limits. Map existing fields only after seeing their names and types. The service rejects out-of-order ranks and excessive result counts. Verify ties and scoring against a notebook export as described in [testing](09-Tests.md).

## Conversations

The current UI keeps chat threads in memory. No persistent conversation endpoints are exposed. For a later release, evaluate list, create, read and delete operations under `/api/v1/conversations` along with ownership, retention and a separate migration proposal. This version creates no tables.
