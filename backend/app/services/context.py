"""Assemble cited evidence only. No provider, prompt or answer generation."""

from ..schemas import PreparedContext, Result

# A character budget for the evidence text, independent of any future tokenizer.
DEFAULT_MAX_CHARS = 12_000


def prepare_context(
    evidence: list[Result], *, max_chars: int = DEFAULT_MAX_CHARS
) -> PreparedContext | None:
    """Select whole passages in retrieval order. Original ranks link to full citations."""
    if max_chars <= 0:
        raise ValueError("The context budget must be positive.")

    blocks = []
    ranks = []
    seen = set()
    remaining = max_chars
    for hit in evidence:
        key = " ".join(hit.chunk_text.casefold().split())
        if key in seen:
            continue

        # Never truncate a passage in the middle of a condition or exception.
        block = f"[{hit.rank}] {hit.chunk_text}"
        cost = len(block) + (2 if blocks else 0)
        if cost > remaining:
            continue
        blocks.append(block)
        ranks.append(hit.rank)
        seen.add(key)
        remaining -= cost

    if not blocks:
        return None
    return PreparedContext(text="\n\n".join(blocks), source_ranks=ranks)
