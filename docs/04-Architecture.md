# 04 · Architecture

The browser sends a query and maximum result count to `POST /api/v1/search`. FastAPI validates the payload and passes it to [chat.py](../backend/app/services/chat.py). The mode is fixed by the server. The client cannot choose a file, Python module or database.

1. [intent.py](../backend/app/services/intent.py) normalizes a copy of the query for English matching. Recognized unsupported languages get a short English reply without a search.
2. Complete social messages and clearly unrelated requests receive a preset reply without a retrieval call. Uncertain topics, including an NBC question following a greeting, go to search.
3. The retriever receives the original query and limit. Sample and local searches trim trailing question and exclamation marks before BM25 tokenization. The hybrid adapter receives the original text.
4. [relevance.py](../backend/app/services/relevance.py) checks whether the results contain topic evidence. No evidence produces an English no-match message. The API preserves the original ranked list for citation lookup and evaluation.
5. When the client requests context or an answer, [context.py](../backend/app/services/context.py) selects whole, distinct passages from the evidence and labels them with their original ranks. The [API guide](06-Search-API.md#prepared-context) shows how to inspect this step.
6. With `generate_answer: true` and usable evidence, [gemini.py](../backend/app/services/gemini.py) sends the current question and selected passages to Gemini. The read-only retrieval connection has already closed. The backend checks each citation and quote before showing the answer. [The walkthrough](10-Future-LLM.md) covers the prompt, privacy and fallback behavior.

| Operation | Standalone path | Existing hybrid path |
| --- | --- | --- |
| Initialization | Build an in-memory BM25 index from original text or tokens | Load a reviewed adapter that wraps the existing pipeline |
| Search | Clean query terms, score matching units, return top matches | Open a read-only connection and pass query, limit and connection to the adapter |
| Ranking | Notebook BM25 functions | Existing BGE-M3, dense search, BM25 and RRF, supplied by the project |
| Chat presentation | Answer with links to cited sources | Same answer view with direct NBC links |

The API limits responses to the declared passage fields. It drops embeddings and unrelated metadata. The browser groups results by question and persists chat history locally in browser storage; it does not create server-side conversations. Search is stateless, so a follow-up question should name its topic explicitly.
