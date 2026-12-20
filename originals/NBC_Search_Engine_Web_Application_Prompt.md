# NBC Search Engine --- Web Application Development Prompt

## 1. Your Role

Act as a Senior Full-Stack Developer, Software Architect, and UI/UX
Engineer with strong experience in:

-   Next.js, React, and TypeScript
-   Python and FastAPI
-   PostgreSQL and pgvector
-   Information Retrieval and Hybrid Search
-   Modern AI chatbot interfaces
-   REST API design
-   Docker and application architecture

Your responsibility is to transform my existing notebook-based NBC
Search Engine project into a modern, web-based search application.

Work professionally. Prioritize maintainability, modular architecture,
clean code, usability, and correctness.

Do not generate unnecessary code or introduce technologies that are not
required.

------------------------------------------------------------------------

## 2. Project Background

This project is an NBC (National Bank of Cambodia) regulatory document
search engine.

The system allows users to ask natural-language questions about NBC
banking regulations and retrieve relevant passages from regulatory
documents.

The current retrieval implementation includes:

1.  Dense semantic retrieval using `BAAI/bge-m3`.
2.  BM25 keyword retrieval.
3.  Hybrid retrieval combining dense and BM25 results.
4.  Reciprocal Rank Fusion (RRF) for ranking the combined results.
5.  PostgreSQL with pgvector for storing document chunks and embeddings.

The PostgreSQL database is already running locally through Docker.

**Important database safeguards:**

-   The existing database contains my current document chunks and
    embeddings.
-   Reuse the existing PostgreSQL database and its current schema.
-   Do not delete, recreate, reset, or overwrite existing database
    records.
-   Do not modify or remove the existing Docker volume.
-   Do not run destructive SQL statements.
-   Inspect the existing database configuration and retrieval
    implementation before integration.
-   Do not assume that the database schema or retrieval implementation
    is different from what exists in the repository.

The LLM integration is intentionally postponed.

For the current development stage, the application must return relevant
retrieved passages and their original document references without
generating AI answers.

------------------------------------------------------------------------

## 3. Technology Stack (Mandatory)

### Frontend

-   Next.js (App Router)
-   React
-   TypeScript
-   Tailwind CSS
-   shadcn/ui
-   Lucide React icons

### Backend

-   Python
-   FastAPI
-   Pydantic
-   SQLAlchemy only where appropriate
-   A PostgreSQL driver compatible with the existing database

### Database and Retrieval

-   Existing PostgreSQL database
-   Existing pgvector extension
-   Existing document chunks and embeddings
-   Existing dense retrieval implementation
-   Existing BM25 retrieval implementation
-   Existing RRF implementation

### Communication

-   REST API
-   JSON request/response format
-   Fetch API or another appropriate HTTP client

Do not introduce Redis, Kafka, Kubernetes, or other unnecessary
infrastructure.

Do not replace the existing embedding model or retrieval algorithm.

------------------------------------------------------------------------

## 4. Main Development Objective

Build a professional web-based NBC Search Engine with a user experience
inspired by ChatGPT and Claude.

The application should provide:

-   A modern conversational search interface.
-   A sidebar containing conversation history.
-   A central chat interface.
-   A message input area.
-   Search result presentation.
-   Document citations and source references.
-   A responsive layout for desktop and mobile devices.

The application must be designed as a search engine, not simply a
generic chatbot.

The most important functionality is retrieving relevant information from
NBC regulatory documents and showing users the original sources.

------------------------------------------------------------------------

## 5. Frontend UI/UX Requirements

### A. Overall Layout

Create a clean, modern, minimal interface.

Use a layout inspired by ChatGPT and Claude.

**Sidebar (left):**

-   NBC Search Engine logo and application name.
-   New Chat button.
-   Conversation history.
-   Ability to select previous conversations.
-   Settings area.
-   Collapsible sidebar.

**Main content area:**

-   Welcome screen when there is no conversation.
-   Chat messages when a conversation starts.
-   User messages displayed clearly.
-   Search results displayed in a readable format.
-   Source and citation sections associated with search results.

**Bottom input area:**

-   Large message input field.
-   Send button.
-   Enter to submit.
-   Shift + Enter for a new line.
-   Disabled send button when the input is empty or a request is
    processing.
-   Loading state while searching.

### B. Welcome Screen

When users open the application for the first time, display:

**Application title:** NBC Search Engine

**Subtitle:** Search and explore National Bank of Cambodia regulations.

Provide a few example questions:

-   What is the minimum liquidity coverage ratio required for banks?
-   What are the capital adequacy requirements for commercial banks?
-   What are the regulations regarding loan classification?
-   What are the requirements for maintaining minimum reserve balances?

These are example questions only. Do not hardcode answers.

Allow users to click an example question to populate or submit it.

### C. Chat Interface

Implement a conversational interface.

Requirements:

-   Distinguish user messages from search results.
-   Maintain message order.
-   Display timestamps where appropriate.
-   Provide loading indicators.
-   Handle API errors gracefully.
-   Support long regulatory passages without breaking the layout.
-   Use readable typography and spacing.

### D. Search Result and Citation Components

This is the most important UI component.

Each retrieved result should display:

-   Document title or document ID.
-   Prakas number, if available.
-   Page number.
-   Chunk ID.
-   Retrieval rank.
-   RRF score, if available.
-   Relevant passage text.
-   Original document filename, if available.

Design each result as a clean source card.

Allow users to expand or collapse long passages.

Provide a clear citation label such as:

`[1] NBC Document – Page 12`

**Important citation rules:**

-   Display only metadata returned by the backend.
-   Never invent document titles, page numbers, Prakas numbers, or
    citations.
-   Do not interpret RRF scores as confidence percentages.
-   Clearly distinguish retrieved passages from generated answers.
-   Do not generate a synthesized answer in this development phase.

If the backend returns no results, display a helpful message.

------------------------------------------------------------------------

## 6. Backend API Requirements

Build a FastAPI application.

Organize the backend into modular components.

Suggested structure:

``` text
backend/
    app/
        main.py
        api/
            routes/
                search.py
                conversations.py
        schemas/
            search.py
            conversation.py
        services/
            retrieval_service.py
            embedding_service.py
            conversation_service.py
        database/
            connection.py
        core/
            config.py
    tests/
    requirements.txt
```

You may adjust this structure if the existing repository has a better
organization.

### A. Search Endpoint

Create:

`POST /api/v1/search`

Example request:

``` json
{
  "query": "What is the liquidity coverage ratio?",
  "top_k": 5
}
```

Illustrative response schema:

``` json
{
  "query": "What is the liquidity coverage ratio?",
  "results": [
    {
      "rank": 1,
      "chunk_id": "example_chunk",
      "document_id": "NBC054",
      "document_title": "Example NBC Regulation",
      "prakas_no": "Example Prakas Number",
      "page_number": 12,
      "source_filename": "example.pdf",
      "chunk_text": "Retrieved regulatory passage...",
      "rrf_score": 0.03
    }
  ],
  "total_results": 1
}
```

The example values are illustrative only.

Use the actual database schema and available metadata. Optional fields
should be nullable or omitted when the source data does not contain
them.

### B. Retrieval Integration

Integrate the existing retrieval implementation.

The expected retrieval workflow is:

1.  Receive a user's question.
2.  Generate the query embedding using the existing `BAAI/bge-m3` model.
3.  Perform dense retrieval using the existing pgvector database.
4.  Perform BM25 retrieval using the existing implementation.
5.  Combine the ranked results using the existing RRF algorithm.
6.  Return the final ranked passages with their original metadata.

**Important integration rules:**

-   Do not implement a new RRF algorithm if one already exists.
-   Do not duplicate embedding logic unnecessarily.
-   Reuse existing database connections and query logic where possible.
-   Preserve the current retrieval behavior.
-   Do not modify the stored embeddings.
-   Make retrieval functions reusable and independent of notebook
    execution.
-   If the current notebook code cannot be imported directly, extract
    the necessary functions into Python modules while preserving their
    logic.
-   Do not silently change retrieval parameters, preprocessing, ranking
    behavior, or result limits. Document any required changes and
    explain why.

### C. Health Check Endpoint

Create:

`GET /api/v1/health`

Return the API status and database connectivity status.

Do not expose database credentials or sensitive configuration.

### D. Conversation Endpoints

Prepare the API structure for future conversation history.

Potential endpoints:

-   `GET /api/v1/conversations`
-   `POST /api/v1/conversations`
-   `GET /api/v1/conversations/{conversation_id}`
-   `DELETE /api/v1/conversations/{conversation_id}`

For this initial stage, implement only functionality that can be
supported reliably.

Do not create fake persistent conversation history. If persistence
requires new tables, propose the schema and migration first.

------------------------------------------------------------------------

## 7. Database Safety Guidelines

The PostgreSQL database already runs through Docker.

Follow these rules strictly:

1.  Inspect `docker-compose.yml` before making changes.
2.  Inspect the existing PostgreSQL configuration.
3.  Identify the existing `chunks` table and its columns.
4.  Verify pgvector connectivity.
5.  Reuse the existing `DATABASE_URL` configuration where appropriate.
6.  Never hardcode credentials.
7.  Use environment variables through `.env`.
8.  Add `.env.example` containing placeholder values only.
9.  Never commit `.env`.
10. Do not delete existing Docker volumes.
11. Do not execute `DROP TABLE`, `TRUNCATE`, or destructive migrations.
12. Do not recreate the database to make the application work.

If a new table is necessary, propose a separate, non-destructive
migration and explain the change before applying it. Do not apply schema
changes without approval.

Do not expose PostgreSQL directly to the browser. Only the backend may
communicate with the database.

------------------------------------------------------------------------

## 8. Code Quality and Architecture Guidelines

Follow these development principles:

-   Separation of concerns.
-   Modular architecture.
-   Reusable components.
-   Clear naming conventions.
-   Type safety.
-   Proper exception handling.
-   Environment-based configuration.
-   No hardcoded secrets.
-   No unnecessary dependencies.
-   No duplicate business logic.
-   No placeholder functionality presented as completed functionality.

Frontend and backend must remain separate applications.

Do not put database retrieval logic in frontend code.

Do not expose database credentials, embeddings, or internal database
queries to the browser.

The backend is the only component allowed to communicate directly with
PostgreSQL.

Use appropriate CORS configuration so the frontend can communicate with
the backend during local development. Do not use unrestricted CORS in a
production configuration.

------------------------------------------------------------------------

## 9. Testing Requirements

Implement basic tests for:

### Backend

-   API health check.
-   Valid search request.
-   Empty query validation.
-   Database connection errors.
-   Empty search results.
-   Retrieval response metadata.

### Frontend

-   Welcome screen rendering.
-   Message input behavior.
-   Sending a question.
-   Loading state.
-   Search result rendering.
-   Empty result handling.
-   API error handling.

Use mocked retrieval results for frontend tests rather than requiring a
live database.

Do not claim tests passed unless they have actually been executed.
Report any tests that could not be run and explain why.

------------------------------------------------------------------------

## 10. Future LLM Integration (DO NOT IMPLEMENT NOW)

Keep the architecture ready for future LLM integration.

The future workflow will be:

``` text
User Question
    ↓
Hybrid Retrieval (Dense + BM25)
    ↓
RRF Ranking
    ↓
Top Retrieved Passages
    ↓
Context Construction
    ↓
LLM Answer Generation
    ↓
Grounded Answer + Source Citations
```

However, do not:

-   Install an LLM provider unnecessarily.
-   Create fake AI answers.
-   Add an LLM API key requirement.
-   Generate answers using hardcoded text.

For the current version, display retrieved document passages directly.

Keep retrieval and answer generation as separate responsibilities so an
LLM can be added later without rewriting the retrieval layer.

------------------------------------------------------------------------

## 11. Development Workflow (VERY IMPORTANT)

Do not immediately generate the entire application.

Follow these stages.

### Stage 1: Repository Inspection

Before writing code:

1.  Inspect the repository structure.
2.  Read the existing `README.md`.
3.  Inspect `docker-compose.yml`.
4.  Inspect the hybrid search evaluation notebook.
5.  Identify the current RRF implementation.
6.  Identify the database schema and connection configuration.
7.  Identify the existing embedding and BM25 implementations.
8.  Identify which functions can be reused.
9.  Determine how the existing database is exposed to the host and which
    port the backend should use.
10. Identify any notebook-only dependencies or code that cannot safely
    be imported by an API process.

Then provide:

-   Current architecture summary.
-   Proposed application architecture.
-   Files that need to be created.
-   Existing files that need modification.
-   Potential integration issues.
-   Database safety considerations.
-   Proposed implementation sequence.

**Do not modify any files during this stage.**

### Stage 2: Backend Implementation

After repository inspection and approval of the plan:

1.  Create the FastAPI application.
2.  Configure database connectivity.
3.  Extract and integrate retrieval functions.
4.  Implement the search endpoint.
5.  Implement health checks.
6.  Add request and response schemas.
7.  Test the API.
8.  Confirm that the existing database records and embeddings have not
    been modified.

### Stage 3: Frontend Implementation

1.  Initialize Next.js.
2.  Configure TypeScript and Tailwind CSS.
3.  Install and configure shadcn/ui.
4.  Build the main layout.
5.  Implement the sidebar.
6.  Implement the welcome screen.
7.  Implement the chat interface.
8.  Implement source cards and citations.
9.  Integrate the frontend with FastAPI.
10. Add responsive desktop and mobile layouts.

The frontend may initially use mock search results while the backend is
being developed. Clearly separate mock data from real API responses.

### Stage 4: Integration Testing

Verify:

1.  Frontend can communicate with FastAPI.
2.  FastAPI can communicate with PostgreSQL.
3.  Search requests reach the existing RRF implementation.
4.  Results contain correct document metadata.
5.  Citations display the original source information.
6.  Existing database records remain unchanged.
7.  Errors are handled properly.
8.  The application works when started using the documented commands.

### Stage 5: Documentation

Update `README.md` with:

-   Technology stack.
-   Application architecture.
-   Project structure.
-   Installation instructions.
-   Environment configuration.
-   Existing Docker database requirements.
-   Backend startup commands.
-   Frontend startup commands.
-   API documentation.
-   Testing instructions.
-   Current limitations.
-   Future LLM integration plan.

------------------------------------------------------------------------

## 12. Final Instructions

Work carefully and professionally.

Prioritize correctness over speed.

Do not invent existing functionality.

Do not silently change the existing retrieval implementation.

Do not modify existing notebook experiments unless necessary.

Keep the existing data pipeline and retrieval experiments intact.

If something is unclear, inspect the source code rather than making
assumptions.

If an important integration decision could affect existing data or
retrieval behavior, stop and explain the issue before proceeding.

**Start with Stage 1: Repository Inspection. Do not write or modify any
code until you have presented the inspection results and proposed
implementation plan.**
