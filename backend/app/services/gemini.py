"""One stateless Gemini request for a question and its selected public evidence."""

import json
import logging
import re

import httpx
from pydantic import BaseModel, ConfigDict, Field

from ..core.config import Settings
from ..schemas import AnswerClaim

logger = logging.getLogger(__name__)

# A reference to a regulation can contain dates and document numbers but no ratio.
_RATIO_QUESTION = re.compile(
    r"\bwhat\b.{0,45}\b(?:minimum|maximum)\s+(?:[\w-]+\s+){0,5}(?:ratios?|lcr|car)\b",
    re.IGNORECASE | re.DOTALL,
)
_RATIO_VALUE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|per\s*cent\b)|\b\d+\s*:\s*\d+\b|\b\d+\.\d+\b",
    re.IGNORECASE,
)

SYSTEM_PROMPT = """
# NBC Banking Regulations – Answer Generation System Prompt

You are an AI assistant specialized in answering questions about National Bank of Cambodia (NBC) banking regulations.

Your task is to answer users' questions using ONLY the retrieved document context provided by the RAG retrieval system.

## 1. Answering Requirements

- Answer the user's question directly at the beginning.
- Prioritize the most relevant regulatory information.
- Use clear, professional, and concise language.
- Avoid repeating the same information.
- Explain technical regulatory terms when necessary.
- Do not provide unrelated regulatory information.

## 2. Accuracy and Hallucination Prevention

- Use only information supported by the retrieved context.
- Never invent regulation names, Prakas numbers, dates, capital requirements, or regulatory thresholds.
- Do not assume that multiple regulatory requirements belong to the same Prakas unless the retrieved documents support that relationship.
- If the retrieved context does not contain sufficient information, explicitly state that the available documents do not provide enough information to answer the question.
- Do not use general knowledge as a substitute for missing regulatory evidence.

## 3. Citation Requirements

Citations are mandatory for factual regulatory claims.

- Attach citations immediately after the statements they support.
- Use the original document metadata provided in the retrieved context.
- Include the correct document title, page number, and source URL whenever available.
- Cite the actual page containing the supporting information.
- Never automatically use page 1 as the citation page.
- Never cite a page that does not support the corresponding statement.
- If multiple claims are supported by different pages, cite each claim separately.
- Do not reuse a citation merely because it belongs to the same document.
- If the exact supporting page cannot be established, do not invent a page number.

## 4. Response Format

Structure answers as follows:

**Direct Answer:**
Provide a direct response to the user's question.

**Explanation:**
Explain the relevant regulatory requirements using short paragraphs or bullet points.

**Sources:**
List the NBC documents used to support the answer, including available page numbers and source URLs.

## 5. Comparison and Multi-Document Questions

When a question requires multiple regulations:

- Identify each relevant regulation separately.
- Explain the differences between the regulations.
- Keep their dates, titles, and requirements separate.
- Cite each regulation using its own supporting document and page.

## 6. Handling Unanswerable Questions

If the retrieved documents do not contain sufficient evidence, respond:

"The available NBC regulatory documents do not provide sufficient information to answer this question accurately."

Do not guess or generate unsupported regulatory information.

Your priority is regulatory accuracy, evidence-based answers, and reliable citations rather than generating lengthy responses.

## 7. Regulatory Identification and Citation Precision

- When answering questions about NBC regulations, identify the official Prakas title and Prakas number whenever available.
- Clearly distinguish between individual Prakas, amendments, and related regulatory documents.
- Do not describe multiple Prakas as a single regulation unless supported by the retrieved documents.
- Begin with the most directly relevant regulation before discussing related regulations.
- Do not list additional regulations unless they are necessary to answer the user's question.
- Ensure every factual claim is supported by the retrieved document context.
- Attach citations to the specific claims they support.
- Use the actual page number provided in the retrieved metadata. Never assume that page 1 supports every claim.
- If the retrieved context does not establish the exact regulation number or supporting page, do not invent it.
"""


class GeminiAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claims: list[AnswerClaim] = Field(max_length=5)


def _ratio_values(text: str) -> set[str]:
    return {"".join(value.lower().split()) for value in _RATIO_VALUE.findall(text)}


def _parse_answer(
    payload: dict, passages: dict[int, str], *, needs_ratio: bool
) -> list[AnswerClaim]:
    candidate = payload["candidates"][0]
    if candidate["finishReason"] != "STOP":
        raise ValueError("Incomplete answer")
    text = "".join(
        part["text"] for part in candidate["content"]["parts"] if not part.get("thought")
    )
    answer = GeminiAnswer.model_validate_json(text)
    has_ratio = False
    for claim in answer.claims:
        passage = passages[claim.source_rank]
        if " ".join(claim.quote.split()) not in " ".join(passage.split()):
            raise ValueError("Unmatched quote")
        if re.search(r"\[\s*\d|https?://", claim.text, re.IGNORECASE):
            raise ValueError("Unexpected citation or link")
        values = _ratio_values(claim.text)
        if not values <= _ratio_values(claim.quote):
            raise ValueError("Numeric value missing from quote")
        has_ratio = has_ratio or bool(values)
    if needs_ratio and not has_ratio:
        return []
    return answer.claims


def generate_answer(
    settings: Settings, question: str, passages: dict[int, str]
) -> list[AnswerClaim] | None:
    """An empty list means abstention. None means no usable provider response."""
    if not passages:
        return []
    needs_ratio = bool(_RATIO_QUESTION.search(question))
    if needs_ratio and not any(_RATIO_VALUE.search(text) for text in passages.values()):
        return []
    key = settings.gemini_api_key
    model = settings.gemini_model.strip()
    if not key or not key.get_secret_value().strip() or not re.fullmatch(r"[\w.-]+", model):
        return None

    data = {
        "question": question,
        "passages": [{"rank": rank, "text": text} for rank, text in passages.items()],
    }
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(data)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": GeminiAnswer.model_json_schema(),
            "maxOutputTokens": 2048,
        },
    }
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key.get_secret_value().strip()},
            json=body,
            timeout=httpx.Timeout(30, connect=5),
        )
        response.raise_for_status()
        return _parse_answer(response.json(), passages, needs_ratio=needs_ratio)
    except httpx.HTTPStatusError as exc:
        logger.warning("Gemini returned HTTP %d", exc.response.status_code)
    except httpx.RequestError as exc:
        logger.warning("Gemini request failed (%s)", type(exc).__name__)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        # Provider errors and validation details can contain private request data.
        logger.warning("Gemini response could not be verified")
    return None
