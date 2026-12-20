# 02 · Inspection and data

The supplied [BM25 notebook](../originals/NBC_BM25_v2.ipynb) records an earlier run over 77 tokenized documents in Google Drive. The underlying JSON files were absent. No current document count can be inferred from that saved output.

| Notebook behavior | Treatment |
| --- | --- |
| `clean_tokens`, `preprocess`, spelling normalization, Porter stemming and stop words | Extracted with the same logic |
| `build_index`, `tf`, `df`, `idf_bm25`, `bm25_score`, `rank_bm25` | Extracted into [bm25.py](../backend/app/services/bm25.py) with corpus and index passed explicitly |
| File/page indexing with best unit per parent | Kept in the functions. The standalone collections use one supplied excerpt per indexing unit. |
| `k1=1.5` and `b=0.75` | Preserved. The function defaults to ten results. The API explicitly requests up to five by default. |
| `reciprocal_rank` | Evaluates the first relevant hit. This function cannot combine ranked lists. |
| Drive mounting, paths, notebook installation commands, title overrides, example queries, evaluation and CSV export | Kept outside the API. No notebook cells run on startup. |

**Unknowns.** The NBC repository README, Docker Compose file, actual chunk columns, original embeddings, connection settings, query encoder and hybrid ranking code were absent. The earlier TF-IDF experiment is outside the requested hybrid path. Do not assume that the document-level BM25 experiment is identical to the chunk-level hybrid system.

## Search your own passage export

1. Prepare a UTF-8 JSON array following [the sample](../sample/excerpts.json). Each object needs `chunk_text` and at least one source identifier. Include original tokens as an optional `tokens` array if the original tokenization is available.
2. Save the array in `backend/private-data/passages.json`. Keep it private.
3. Create `backend/.env` using `backend/.env.example`. Set the following values and restart FastAPI.

```dotenv
SEARCH_MODE=local
CORPUS_PATH=private-data/passages.json
```

Confirm `mode=local` and the expected count at the health endpoint. An invalid or empty export disables search. A token list alone cannot reproduce the source text faithfully. Supply the actual passage for display. Without saved tokens the standalone loader splits the original text on whitespace before applying the notebook cleaning function.

The standalone indexes use different source units and corpus statistics from the original experiments. Compare results only when the corpus and indexing units match. No BM25 score is displayed as an RRF score.
