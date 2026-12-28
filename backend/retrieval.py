"""Finds the chunks that can support an answer, and drops the ones that can't."""

from dataclasses import dataclass

from ai_types import AIClient
from cost_tracker import ModelCall
from store import DocumentStore, Match


@dataclass(frozen=True)
class Source(Match):
    """A chunk that passed the guardrail."""

    number: int  # what the answer cites it as: [Chunk 1], [Chunk 2], ...


@dataclass(frozen=True)
class Retrieval:
    sources: list[Source]  # the closest first
    found: int  # chunks before the guardrail
    best_distance: float | None  # None when there is nothing to search
    threshold: float
    guardrail_triggered: bool  # something was found, but nothing close enough


@dataclass(frozen=True)
class RetrievalResult:
    retrieval: Retrieval
    embedding: ModelCall


def apply_guardrail(matches: list[Match], threshold: float) -> Retrieval:
    """Keeps the matches up to the threshold. Cosine distance: 0 is the same, 1 is unrelated."""
    ordered = sorted(matches, key=lambda match: match.distance)
    kept = [match for match in ordered if match.distance <= threshold]
    return Retrieval(
        sources=[Source(**vars(match), number=i) for i, match in enumerate(kept, start=1)],
        found=len(ordered),
        best_distance=ordered[0].distance if ordered else None,
        threshold=threshold,
        guardrail_triggered=bool(ordered) and not kept,
    )


async def retrieve(
    question: str, ai: AIClient, store: DocumentStore, *, top_k: int, threshold: float
) -> RetrievalResult:
    embeddings = await ai.embed([question])
    matches = await store.search(embeddings.vectors[0], top_k)
    return RetrievalResult(
        apply_guardrail(matches, threshold), ModelCall(embeddings.model, embeddings.tokens)
    )
