from ..schemas import SearchRequest, SearchResponse
from .context import prepare_context
from .gemini import generate_answer
from .intent import INTENT_RESPONSES, classify_query
from .relevance import select_evidence
from .retrieval import RetrievalService


def handle_query(
    request: SearchRequest, retrieval_service: RetrievalService
) -> SearchResponse:
    intent, topic = classify_query(request.query)
    if intent != "search":
        return SearchResponse(
            query=request.query,
            mode=retrieval_service.settings.search_mode,
            intent=intent,
            message=INTENT_RESPONSES[intent],
            results=[],
            total_results=0,
        )

    response = retrieval_service.search(request)
    checked = check_results(
        topic, response, include_context=request.include_context or request.generate_answer
    )
    if not request.generate_answer or not checked.results:
        return checked

    context = checked.context
    if not request.include_context:
        checked.context = None
    if not context:
        checked.answer_status = "insufficient_evidence"
        return checked

    # Only pass public citation fields. Keep filenames, URLs and search scores local.
    selected = [hit for hit in checked.results if hit.rank in context.source_ranks]
    passages = {hit.rank: hit.chunk_text for hit in selected}
    metadata = {}
    for hit in selected:
        fields = hit.model_dump(include={"document_title", "page_number"}, exclude_none=True)
        # Hybrid OCR numbers are unreliable unless the source was reviewed.
        if hit.prakas_no and (hit.document_title or checked.mode != "hybrid"):
            fields["prakas_no"] = hit.prakas_no
        metadata[hit.rank] = fields
    claims = generate_answer(
        retrieval_service.settings, request.query, passages, metadata=metadata
    )
    if claims is None:
        checked.answer_status = "unavailable"
    elif not claims:
        checked.answer_status = "insufficient_evidence"
    else:
        checked.answer_status = "answered"
        checked.answer = claims
    return checked


def check_results(
    topic: str, response: SearchResponse, *, include_context: bool
) -> SearchResponse:
    """Apply the same post-retrieval checks in the API and offline evaluation."""
    evidence = select_evidence(topic, response.results)
    if not evidence:
        return response.model_copy(
            update={
                "results": [],
                "total_results": 0,
                "message": INTENT_RESPONSES["no_results"],
            }
        )

    # Keep the original ranked search results for browsing and citation lookup.
    if include_context:
        return response.model_copy(update={"context": prepare_context(evidence)})
    return response
