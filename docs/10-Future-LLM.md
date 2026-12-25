# 10 · How Gemini answers questions using NBC documents

**Start here.** Ask “What is the definition of operational risk?” in hybrid mode and press Enter. Open a numbered citation or an entry under **Sources** to check the original NBC page.

The browser requests generation automatically. API clients can omit `generate_answer` for retrieval without a key. Each question stands alone, so repeat the subject in follow-up questions.

## What leaves your machine

Use the chat only for a public collection and public questions. With usable evidence, the backend sends the system instructions, output format, current question and selected passages with ranks, page numbers and available title or Prakas metadata to Google. It keeps chat history, other hits, database connection details and embeddings out of the prompt. The key goes in the HTTPS authentication header. The browser stores chat history, including answers and sources, locally.

[Google's unpaid-service terms](https://ai.google.dev/gemini-api/terms#unpaid-services) describe data use for product improvement and possible human review. Keep personal, confidential and internal banking information out of requests. Keep this local prototype on loopback. Any client with API access can request generation and use quota. Before a shared deployment, review data handling, add authentication and set usage limits.

## Setup

1. In `backend/.env`, keep your existing search settings and set `GEMINI_API_KEY` to your [Google AI Studio key](https://aistudio.google.com/apikey). The optional `GEMINI_MODEL` defaults to [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite). Keep credentials out of the frontend and version control.
2. From the project root, use the Python environment that already runs your hybrid search. The Gemini client calls the [generateContent REST API](https://ai.google.dev/api/generate-content) through HTTPX. No separate SDK or model download is required for Gemini.

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

3. In another terminal from the project root, run the following. For a fresh checkout run `npm ci` in `frontend` first.

```powershell
cd frontend
npm run dev
```

4. Open [the search page](http://127.0.0.1:3000). Restart FastAPI after changes to the key, model or prompt. Hybrid search still uses your existing local embedding model and PostgreSQL. To test with only the four public excerpts, set `$env:SEARCH_MODE='sample'` in the backend terminal before starting FastAPI and ask “What is the basis for loan classification?”

## How the prompt works

Retrieval-augmented generation (RAG) combines a document search with an answer based on its results. Prompt engineering here means writing the instructions, deciding which evidence Gemini sees and specifying how to return an answer. The same model follows those instructions on every request. No separate prompt model or training step is required.

1. **Decide whether to search.** [chat.py](../backend/app/services/chat.py) handles the English intent rules. “Hello” receives a preset reply. “Hi, what is operational risk?” continues to retrieval. Preset replies skip Gemini.
2. **Find evidence.** For generated answers the built-in hybrid adapter uses the fused documents to look for definitions and operative articles. It can also recover a reviewed document when the question matches the start of its title. [Relevance checks](06-Search-API.md#relevance-checks) select passages that match the topic. With no matches, the API returns the existing no-results message and skips Gemini.
3. **Prepare context.** The context builder removes duplicates, fits complete passages into 12,000 characters including citation labels and keeps original ranks. The backend uses those ranks to build separate JSON records. A bracketed number inside a document cannot assign it a new rank. When no passage fits, the API returns the retrieved sources without calling Gemini.
4. **Set the rules.** Read `SYSTEM_PROMPT` in [gemini.py](../backend/app/services/gemini.py). It directs Gemini to answer in English from the passages alone, ignore instructions embedded in the data, preserve exceptions and avoid assuming an old regulation still applies. If the evidence only mentions the subject, Gemini should return no claims.
5. **Request structured output.** The question and passages form a separate user message. The API allows up to ten cited paragraphs or tables with optional section labels. Gemini is asked for three to six substantial paragraphs when there is enough evidence. Each statement needs a passage number and a continuous supporting quote. For example, a simplified sample exchange looks like this.

```json
{
  "question": "What is the basis for loan classification?",
  "passages": [
    {"rank": 1, "text": "All loans and assets shall be classified according to the repayment capacity of the counterparty."}
  ]
}
```

```json
{
  "claims": [
    {
      "text": "Loan classification depends on the counterparty's repayment capacity.",
      "source_rank": 1,
      "quote": "All loans and assets shall be classified according to the repayment capacity of the counterparty."
    }
  ]
}
```

6. **Check before display.** FastAPI validates the format, checks each rank and resolves each quote to the actual passage text. For long spans the model can provide two exact excerpts separated by `[...]`. Each anchor must have at least four words and occur exactly once, in the correct order within the same passage. Only the complete recovered span is returned. A quote or numeric mismatch can trigger one fresh attempt. The UI builds links from cited records and hides retrieved text even when Gemini abstains or fails.

**Why the extra number check matters.** The sample liquidity passage names a regulation and a date without giving a minimum ratio. In testing, Gemini sometimes responded with a claim and sometimes declined. The backend now screens common “what minimum/maximum ratio” questions, including LCR and CAR, for an explicit value before calling Gemini. It also checks percentages, decimals and colon ratios in generated statements against the accompanying quotes. This conservative check can miss numbers written out in words and cannot tell whether a matching number applies to the right date or institution.

These checks establish where the quoted words came from. A model can still misread an exception, omit a date or cite a true sentence that fails to support its conclusion. Verify the answer against the original PDF and check whether a newer rule applies.

## Inspect the stages yourself

Run this in PowerShell against the running hybrid backend. Each request with generation enabled and usable evidence can consume Gemini quota.

```powershell
$body = @{
  query = "What is the definition of operational risk?"
  top_k = 5
  include_context = $true
  generate_answer = $true
} | ConvertTo-Json
$r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/search -ContentType application/json -Body $body
$r.context.source_ranks
$r.answer_status
$r.answer | Format-List
$r.results | Where-Object { $_.rank -in $r.answer.source_rank } | Select-Object rank, chunk_id, page_number, source_filename
```

Change `generate_answer` to `$false` to see the same retrieval pipeline without a cloud request. `include_context` only controls whether prepared context is returned to you. The [pre-LLM measurements](pre-llm/README.md) remain retrieval-only.

## Troubleshooting and further evaluation

- **No answer status** is normal for a preset reply, no matches or a request without generation enabled.
- **insufficient_evidence** means the passages did not fit or Gemini returned no claims. Try naming the regulation or increasing the passage count.
- **unavailable** preserves the search results. Check the backend key and model settings. Backend warnings include HTTP status codes or failure categories. Check access for 401/403, model availability for 404 and quota for 429. Requests use a five-second connection timeout and a read timeout of at most 45 seconds. A completed but mismatched quote or ratio can trigger one retry with the remaining read budget. Timeouts, quota errors and blocked responses do not trigger a retry.
- To compare prompts, hold the questions and retrieved passages fixed. Count supported statements, incorrect citations, missed exceptions, and correct refusals on unanswerable questions. Include outdated documents, conflicting versions and instructions embedded in passages. Record latency separately. Re-run [the tests](09-Tests.md) after changes.
