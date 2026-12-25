# 13 · How the NBC search engine works

[Project home](../README.md) · [Technology and setup](14-Technology-guide.md) · [Evaluation report](evaluation-current/README.md)

The application answers English questions about indexed National Bank of Cambodia (NBC) documents. **Retrieval-augmented generation (RAG)** means the application finds relevant passages first, then asks Gemini to write an answer using those passages. The application builds the links back to the original documents.

This guide follows the configured **hybrid** application. The sample and local modes use a simpler search path. The implementation and measurements described here were checked on 25 December 2026.

| Start here | What you will learn |
| --- | --- |
| [Steps 1–5](#a-prepare-the-collection-offline) | How a PDF becomes searchable text, keyword counts and vectors. |
| [Steps 6–12](#b-answer-one-question-online) | How a request becomes a preset reply, a cited answer or an explanation of missing evidence. |
| [Steps 13–14](#c-evaluate-and-maintain-the-system) | How to read the scores and locate the source of a failed answer. |

![Three stages of the NBC system covering document preparation, online search and evaluation](NBC-RAG-Architecture.svg)

[Open the diagram as a PDF](NBC-RAG-Architecture.pdf) · [Edit it in diagrams.net](NBC-RAG-Architecture.drawio)

## Four things to distinguish

| Term | Meaning in this project |
| --- | --- |
| Document | A source file, usually an NBC regulation in PDF format. |
| Passage or chunk | One searchable piece of the document. A single PDF can produce many passages. |
| Context | The subset of retrieved passages that fits the evidence budget and is eligible for generation. |
| Claim | A generated paragraph or table with one source rank and a supporting quote. |

**Top K counts passages.** Five results can come from one PDF. A result's rank, a PDF page number and the citation number shown in the browser can all be different.

## A. Prepare the collection offline

These steps describe the notebooks and stored artifacts. They run when preparing a collection. A normal search reads the existing index. The [technology guide](14-Technology-guide.md) explains setup dependencies and the limits of a fresh rebuild.

### 1. Collect and identify the source files

The [PDF folder](../RAG/data/LASTEST%20PRAKAS/) contains 78 PDFs. The application searches the indexed collection, so placing a new PDF here alone does not make it searchable. The source filename connects a database record to its original file and public citation.

**Coverage finding.** The read-only inspection found 77 distinct indexed document IDs and 77 source filenames. All 77 filenames matched local PDFs. The extra file, `PRAKASonEmergencyLiquidityAssistanceforDTIsEN.pdf`, had no matching database filename or same-named extraction. Its inclusion status needs review. A reference to that topic in another file does not establish coverage of the PDF itself.

### 2. Extract and clean each page

The [ingestion notebook](../RAG/src/ingestion/main.ipynb) reads embedded PDF text with PyMuPDF. When cleaned page text is shorter than 30 characters, the notebook can render the page at 300 DPI and run optical character recognition (OCR) with Tesseract. It records page boundaries so later passages can link to a page.

The extraction notebook specifies `eng+khm` OCR language resources. The live chatbot supports English. These are independent settings. The notebook also includes exact and near-duplicate checks. Review flagged pairs before deciding whether to keep both documents.

The [cleanup notebook](../RAG/src/ingestion/clean-file.ipynb) and preprocessing cells produce intermediate JSON files. The workspace has 77 extracted, 77 cleaned and 77 tokenized JSON files. Historical exports can use different identifiers, so check the filename and page before trusting an ID across stages.

### 3. Split the text into searchable passages

The [dense search notebook](../RAG/src/dense_search/dense_vector_search.ipynb) joins cleaned page text while tracking each page's character offsets. It splits at recognized article boundaries. Large articles and longer text without article markers use sentence or fixed-length splitting.

| Notebook setting | Purpose |
| --- | --- |
| `MAX_ARTICLE_SIZE = 1500` | Split longer articles into smaller pieces. |
| `SHORT_DOC = 1200` | Keep short text without article markers together. |
| `CHUNK_SIZE = 800` and `OVERLAP = 150` | Character-based settings for the fallback splitting logic. Actual passage sizes vary. |
| `MIN_CHUNK_SIZE = 40` | Skip very short pieces before adding the document prefix. |

A chunk ID such as `NBC054_p2_c7` identifies document `NBC054`, recorded page 2 and chunk 7. The chunker assigns the starting page. A passage may cross a page boundary, and a failed position lookup can fall back to the first valid page. Verify the original PDF when a page link looks unexpected.

### 4. Create two representations of each passage

- **Meaning.** BGE-M3 converts each passage into a normalized vector of 1,024 numbers. This helps match differently phrased questions. The [saved matrix](../RAG/data/embeddings/nbc_bge_m3_embeddings.npy) has 2,386 rows.
- **Keywords.** The [shared English tokenizer](../RAG/src/keyword_search/preprocess.py) lowercases text, keeps alphanumeric terms, removes common words and applies Porter stemming. The migration counts the remaining terms and stores the passage length for BM25.

The notebook stores dense data in ChromaDB during preparation. The [migration script](../RAG/src/dense_search/migrate_chroma_to_pgvector.py) reads that collection and writes text, metadata, vectors and keyword statistics to PostgreSQL. It can update existing rows. It is separate from application startup and should be evaluated against a separate target before any rebuild.

### 5. Confirm the searchable collection

A read-only comparison matched all 2,386 unique IDs in [chunked.json](../RAG/data/chunks/chunked.json) to PostgreSQL. The document ID, filename, page number and passage text agreed for every matched row. The local embedding matrix has the expected shape. This check did not compare every vector value, re-run OCR or verify legal currency.

## B. Answer one question online

### 6. Start the API and open the chat

[FastAPI startup](../backend/app/main.py) reads settings and constructs the retrieval service. The configured hybrid adapter loads BGE-M3 locally and encodes a warmup string. The [Next.js workspace](../frontend/components/workspace.tsx) checks `GET /api/v1/health` and restores chats saved in the browser.

The user types a question, chooses a maximum passage count and presses Enter. Shift+Enter inserts a line break. The [web client](../frontend/lib/api.ts) sends one request to `POST /api/v1/search`.

```json
{
  "query": "What is the minimum liquidity coverage ratio required for banks?",
  "top_k": 5,
  "generate_answer": true
}
```

The browser sends the current question only. A follow-up such as “What about the minimum?” should name the topic again. The [API schema](../backend/app/schemas.py) requires 1–2,000 characters with at least one letter or number and an integer passage limit between 1 and 50.

### 7. Decide whether to search

The [API route](../backend/app/api/routes.py) gives a valid request to [chat.py](../backend/app/services/chat.py), the workflow controller. [intent.py](../backend/app/services/intent.py) normalizes a copy of the question using Unicode normalization, case folding, punctuation handling and space cleanup. It consumes leading social phrases and checks what remains.

| Example input | Decision | Next action |
| --- | --- | --- |
| `HELLO!!!` or `Hi hello` | Greeting | Return a preset reply. |
| `Thank you`, `Okay` or `Goodbye` | Gratitude, acknowledgment or farewell | Return the corresponding reply. |
| `Who is Messi?` or `How to cook pizza?` | Recognized unrelated message | Explain the NBC scope. |
| Recognized non-English input | Unsupported language | Ask for an English question. |
| `Hi, what is Bakong?` | Search | Search the collection. A relevant passage may still be missing. |
| An unfamiliar question or short identifier | Search | Let retrieval and the evidence checks decide. |
| Whitespace or punctuation only | Invalid request | The API returns HTTP 422 before classification. |

Preset replies skip both document search and Gemini. Language and topic detection use limited patterns. Unrecognized wording can continue to search.

### 8. Retrieve passages and combine the rankings

[RetrievalService](../backend/app/services/retrieval.py) passes the original question and K to the [hybrid adapter](../backend/app/services/hybrid.py) using a read-only PostgreSQL connection.

1. **Dense retrieval** embeds the question and selects up to 50 nearest passages using pgvector cosine distance. The existing maximum distance is 0.65. If there are no dense candidates, retrieval stops.
2. **Keyword retrieval** uses BM25 to rank up to 50 passages by matching terms, their rarity and passage length. It keeps only keyword hits also present in the dense candidate set.
3. **Reciprocal rank fusion (RRF)** combines one-based list positions with equal weights. Each appearance contributes `1 / (60 + rank)`. A dense hit can receive a keyword boost. A keyword-only hit cannot enter this fused list.
4. **Top K** keeps the highest combined ranks, five by default. This score establishes order. It cannot guarantee that a passage contains the answer.

### 9. Find the article that directly answers the question

For answer requests through the built-in hybrid adapter, [evidence.py](../backend/app/services/evidence.py) can look up additional articles in matched documents and regulations identified by a reviewed title. It favors direct definitions and operative provisions while keeping the original result count. A newly added passage may have no RRF score.

The [reviewed source file](../backend/app/services/reviewed_sources.json) supplies verified titles, instrument numbers and selected OCR corrections. A text correction requires a matching filename, chunk ID, page and original prefix. These corrections are applied in memory. The connection closes before generation.

**Worked example from the [saved LCR check](evaluation-current/lcr-check.json)**

| Stage | What happened |
| --- | --- |
| Question | The user asked for the minimum liquidity coverage ratio required for banks. |
| Retrieval alone | Five related passages were returned. The passage containing the requested minimum was absent. |
| Evidence selection | The rule recognized “LCR” and “at least” as relevant to the requested minimum. It promoted `NBC054_p2_c7` to rank 1. |
| Generated response | The returned percentage, 100%, matched the quote from Article 4. The citation linked to page 2. |

The number came from the passage. The selection rule recognizes phrasing and units. This example tests the software against the indexed document and does not establish whether a later regulation supersedes it.

### 10. Check topic relevance and prepare context

[relevance.py](../backend/app/services/relevance.py) removes low-information question words, recognizes terms such as LCR and CAR, and compares stems against passage text and metadata. The current rule requires at least half of the retained topic terms. The [test notes](09-Tests.md) explain how the team evaluated that cutoff.

If no passage passes, the service returns a friendly no-results message. Otherwise the API can retain the original result list for citation lookup while [context.py](../backend/app/services/context.py) uses only eligible passages. It keeps the original rank labels, skips duplicates and fits whole passages within a 12,000-character budget. It skips a passage that would exceed the remaining budget rather than cutting a condition in half. The limit counts characters, not model tokens.

### 11. Build the prompt and call Gemini

[gemini.py](../backend/app/services/gemini.py) checks whether a recognized minimum or maximum ratio question has any candidate ratio value. If required evidence is absent, generation stops. A number elsewhere in the context does not by itself establish the requested rule.

For eligible requests, the backend sends Gemini its system instructions, the current question, selected passage text, ranks and available public metadata. The prompt asks for a direct answer first, followed by supported scope, conditions, calculations or exceptions. The model can return an empty claim list when the main fact is missing.

Each returned claim includes text, a source rank, a quote and an optional section. The model does not choose the hyperlink. Chat history, the database password and retrieval scores stay outside the model prompt.

### 12. Verify the answer and display citations

FastAPI validates the structured response. It checks that each rank refers to a selected passage, resolves the quoted text against that passage and checks recognized ratio values against the quote. Long quotes may use two unique, ordered spans. An evidence mismatch can trigger one retry if enough time remains.

The [answer view](../frontend/components/results.tsx) maps each source rank to the indexed source record, numbers sources in display order and reuses repeated links. Where available, clicking a citation opens an approved NBC HTTPS URL with the PDF page fragment. The chat displays generated text and citations. The API response and browser history can still contain retrieved passages.

| Outcome | What the user sees |
| --- | --- |
| Preset intent | A short English response. |
| No matching passage | A suggestion to try another keyword or Prakas number. |
| `insufficient_evidence` | A message that the available evidence cannot support the answer. |
| `unavailable` | A retry message for missing configuration, a provider problem or failed verification. |
| `answered` | The generated answer with source references. |

An exact quote confirms where the text came from. A reviewer still needs to check whether every statement follows from it.

## C. Evaluate and maintain the system

### 13. Measure retrieval separately from answer quality

The [evaluation datasets](../backend/evaluation/) pair a question with known relevant chunk IDs. An empty list represents an unsupported question in this collection. The [current report](evaluation-current/README.md) contains formulas, per-question results and reproducible commands.

| Evaluation | What was measured | Saved result |
| --- | --- | --- |
| Retrieval only | 46 questions across three splits, repeated three times for timing | 23/24 answerable cases had a labeled hit. 21/22 unsupported cases were rejected. Mean API time was 304 ms. |
| Paired comparison | Same 12 test questions, first without generation and then with the answer pipeline | Mean API time rose from 0.339 to 4.653 seconds. Mean local process RAM rose from 1,980.7 to 1,984.7 MiB. |
| Answer quality | Main facts, supporting passages, quotes and refusal behavior | 5/6 answerable cases covered the core facts. 9/11 paragraphs were fully supported. 11/11 quotes matched. |

**Why Precision@5 can be 20% with a perfect first rank.** Each of the six answerable test questions has one labeled passage. Finding that passage first earns `1/5` precision, `1/1` recall, one hit and reciprocal rank 1. The other four passages are unlabeled. The broader 46-question dataset includes some questions with multiple labeled passages. It scored 25.83% Precision@5, 93.75% Recall@5, 95.83% Hit@5 and 0.8681 MRR@5 over its 24 answerable cases.

The 12 test questions are part of the 46. Repeated requests measure timing and stability. Neither repetition nor reuse creates new independent questions. These scores describe known cases and provisional AI review.

### 14. Follow the evidence when something goes wrong

1. **Missing source.** Compare the expected PDF filename with extracted files and indexed records. Confirm the version and page.
2. **Wrong passage.** Inspect the ranked IDs and the ranks selected for context. Compare retrieval alone with the answer path because only the latter runs the extra article lookup.
3. **No answer despite a good passage.** Check the API status. The saved capital-buffer case ranked the labeled passage first but failed verification. A retrieval hit does not guarantee a generated answer.
4. **Incorrect citation or scope.** Compare each claim with its own quote and full passage. In the trading-book test, one paragraph included a timing requirement from a different passage.
5. **Evaluation gap.** Add independently judged questions and more relevant passage labels. Track incorrect refusals, unsupported answers and provider failures separately.

For launch commands, module locations, dependencies and diagnostic checks, continue to the [technology guide](14-Technology-guide.md).
