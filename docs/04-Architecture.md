# 04 · Architecture

The browser sends a query and maximum result count as JSON. FastAPI validates the payload before calling the selected retrieval service. The mode is fixed by the server. The client cannot choose a file, Python module or database.

| Operation | Standalone path | Existing hybrid path |
| --- | --- | --- |
| Initialization | Build an in-memory BM25 index from original text or tokens | Load a reviewed adapter that wraps the existing pipeline |
| Search | Clean query terms, score matching units, return top matches | Open a read-only connection and pass query, limit and connection to the adapter |
| Ranking | Notebook BM25 functions | Existing BGE-M3, dense search, BM25 and RRF, supplied by the project |
| Presentation | Source fields and original text | Same fields plus original RRF scores if supplied |

The API limits responses to the declared passage fields. It drops embeddings and unrelated metadata. The browser groups results by question and persists chat history locally in browser storage; it does not create server-side conversations. Search is stateless, so a follow-up question should name its topic explicitly.
