# 04 · Architecture

The browser sends a query and maximum result count to `POST /api/v1/search`. FastAPI validates the payload and passes it to [chat.py](../backend/app/services/chat.py). The mode is fixed by the server. The client cannot choose a file, Python module or database.

1. [intent.py](../backend/app/services/intent.py) normalizes a copy of the query for English matching. Recognized unsupported languages get a short English reply without a search.
2. Complete social messages and clearly unrelated requests receive a preset reply without a retrieval call. Uncertain topics, including an NBC question following a greeting, go to search.
3. The retriever receives the original query and limit. Sample and local searches trim trailing question and exclamation marks before BM25 tokenization. The hybrid adapter receives the original text.
4. For answer requests, the built-in hybrid adapter applies [evidence.py](../backend/app/services/evidence.py) after fusion. It promotes direct definitions and operative articles for the requested subject. It can retrieve additional articles from matched source files and multi-word matches at the start of a reviewed title. The original top-K limit still applies. An extra article has no RRF score. Plain searches retain their previous ranking. [relevance.py](../backend/app/services/relevance.py) then checks for topical evidence and issues a no-match response when needed.
5. When the client requests context or an answer, [context.py](../backend/app/services/context.py) selects whole, distinct passages from the evidence and labels them with their original ranks. The [API guide](06-Search-API.md#prepared-context) shows how to inspect this step.
6. With `generate_answer: true` and usable evidence, [gemini.py](../backend/app/services/gemini.py) sends the current question and selected passages to Gemini. The read-only retrieval connection has already closed. The backend checks each citation and quote before showing the answer. [The walkthrough](10-Future-LLM.md) covers the prompt, privacy and fallback behavior.

| Operation | Standalone path | Existing hybrid path |
| --- | --- | --- |
| Initialization | Build an in-memory BM25 index from original text or tokens | Load a reviewed adapter that wraps the existing pipeline |
| Search | Clean query terms, score matching units, return top matches | Open a read-only connection and pass query, limit and connection to the adapter |
| Ranking | Notebook BM25 functions | Existing BGE-M3, dense search, BM25 and RRF, supplied by the project |
| Chat presentation | Answer with links to cited sources | Same answer view with direct NBC links |

The API limits responses to declared fields. The browser groups results by question and saves them locally. Search is stateless, so a follow-up question should name its topic explicitly.

### Evidence corrections

[reviewed_sources.json](../backend/app/services/reviewed_sources.json) contains verified document titles, identifiers and selected OCR corrections. For minimum ratio questions, the adapter recognizes both the full name and the abbreviation (LCR or CAR). It looks for wording such as “LCR of at least” followed by a percentage in the matching regulation. The LCR value and date come from the indexed text of Article 4 on page 2.

Check the source filename, chunk ID, page and original text prefix against the PDF before adding corrections. Keep this file under review after any reindex. The adapter matches the document by filename and checks each text correction by chunk ID, page and prefix. The database, embeddings, keyword statistics and stored RRF inputs remain untouched. Corrected passages are transcriptions and may differ from the OCR stored in PostgreSQL.
