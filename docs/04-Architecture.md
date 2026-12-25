# 04 · RAG system architecture

The NBC Search Engine uses retrieval-augmented generation (RAG) to answer English questions about indexed NBC documents. The application retrieves passages locally, asks Gemini to write an answer from those passages and uses the source records to build page links.

[Printable PDF](NBC-RAG-Architecture.pdf) · [High-resolution PNG](NBC-RAG-Architecture.png) · [Vector SVG](NBC-RAG-Architecture.svg) · [Editable draw.io diagram](NBC-RAG-Architecture.drawio)

![Three panels show offline NBC document indexing, online hybrid search and Gemini answers, and evaluation of retrieval, answer quality and computing resources](NBC-RAG-Architecture.svg)

Read the panels from top to bottom. **A** shows how English PDFs become searchable passages. **B** traces a web question through the configured hybrid backend, including direct replies and the fallback for missing evidence. **C** shows the separate benchmark runs. To edit the diagram, open the `.drawio` file in diagrams.net.

## Offline document preparation

The [ingestion notebooks](../RAG/src/ingestion/) extract PDF text, apply optical character recognition (OCR) where needed and clean the text. The [dense search](../RAG/src/dense_search/) and [keyword search](../RAG/src/keyword_search/) workflows prepare article-aware passages, BGE-M3 vectors and BM25 inputs. PostgreSQL stores passage text, vectors, term frequencies, lengths and source metadata in the `chunks` table. The web application reads this collection through a [read-only connection](../backend/app/database/connection.py). It does not run the notebooks or reindex PDFs when a user asks a question.

## Online question answering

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

The [web client](../frontend/lib/api.ts) requests `generate_answer: true`. The [API schema](../backend/app/schemas.py) defaults to search only when this field is omitted. The API response can contain passage text and evidence quotes. The [chat view](../frontend/components/results.tsx) displays the answer and sources or a friendly message. It maps each claim's source rank to a result and uses an approved NBC HTTPS link when available. PDF links include the page number when known.

The browser saves chats in local storage. The backend processes each question independently without using previous turns as model context. A follow-up question should name its topic explicitly.

## How hybrid search chooses evidence

1. [hybrid.py](../backend/app/services/hybrid.py) embeds the question locally with `BAAI/bge-m3`. The pgvector query returns up to 50 candidates within the configured cosine distance limit of 0.65. An empty dense result ends retrieval.
2. BM25 returns up to 50 keyword hits using the same preprocessing as the indexed collection. Only hits also present in the dense results enter fusion. A passage found only by BM25 cannot enter the fused list.
3. Reciprocal rank fusion (RRF) adds `1 / (60 + rank)` for each list containing the passage. Ranks start at 1. The service returns the top K, which defaults to 5. The score orders passages and does not measure the probability that an answer is correct.
4. For generated answers, the evidence lookup can bring a supporting article into those K slots. For example, the question “What is the minimum liquidity coverage ratio required for banks?” uses “minimum” while Article 4 uses “at least”. The lookup can recover page 2 even when the first five results contain only background material.
5. Relevance checking uses stems, abbreviations and source metadata. A passage must match at least half of the retained topic terms. The context builder keeps distinct, whole passages within a 12,000-character budget. A high topic overlap alone cannot establish a regulatory requirement.

## Model boundary and checks

The configured cloud model is `gemini-3.1-flash-lite`. FastAPI sends system instructions, the current question, selected passages with ranks and limited citation metadata. Credentials stay on the backend. Source URLs, retrieval scores and saved chat history are excluded from the prompt.

| Condition | System behavior |
| --- | --- |
| Blank or punctuation-only input | Request validation rejects the input before retrieval. |
| Recognized social, unsupported-language or unrelated message | Return a preset response without retrieval or Gemini. |
| No dense hits or no topical evidence | Return a no-results message without Gemini. |
| No complete passage fits, or a recognized ratio question lacks any ratio value | Return `insufficient_evidence` before calling Gemini. |
| Gemini abstains or omits a required ratio | Return `insufficient_evidence`. |
| Provider failure or unusable output | Return `unavailable`. A quote or numeric evidence mismatch can trigger one retry if time permits. |
| Claims pass validation | Return `answered` with source ranks for citation rendering. |

The backend checks the response structure, source ranks, quoted spans and recognized ratio values. These checks cannot prove that every claim follows from its quote or that a document remains in force.

## Evaluation

Evaluation runs separately from the request path. The [retrieval report](pre-llm/README.md) covers search quality and local resource use. The [answer report](post-llm/README.md) and [comparison](optimized/README.md) assess generated answers on saved test questions. These reports describe specific runs. They are not live quality scores.

### Evidence corrections

[reviewed_sources.json](../backend/app/services/reviewed_sources.json) contains verified document titles, identifiers and selected OCR corrections. For minimum ratio questions, the adapter recognizes both the full name and the abbreviation (LCR or CAR). It looks for wording such as “LCR of at least” followed by a percentage in the matching regulation. The LCR value and date come from the indexed text of Article 4 on page 2.

Check the source filename, chunk ID, page and original text prefix against the PDF before adding corrections. Keep this file under review after any reindex. The adapter matches the document by filename and checks each text correction by chunk ID, page and prefix. The database, embeddings, keyword statistics and stored RRF inputs remain untouched. Corrected passages are transcriptions and may differ from the OCR stored in PostgreSQL.
