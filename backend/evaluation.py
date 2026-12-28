"""Signals that show how well retrieval works, written to logs/retrieval.jsonl.

There are no labelled answers to compare with, so real precision can't be measured. The best
proxy is the share of the chunks we sent that the answer cites: chunks that are never cited
were probably not relevant. `best_distance` helps to tune SIMILARITY_THRESHOLD.
"""

from collections.abc import Collection
from typing import Any

from logging_config import retrieval_logger
from retrieval import Retrieval


def log_retrieval(
    question: str,
    retrieval: Retrieval,
    *,
    cited: Collection[int] | None = None,
    include_text: bool = False,
) -> None:
    """`cited` are the numbers of the cited sources, or None when no answer was written."""
    kept = len(retrieval.sources)
    fields: dict[str, Any] = {
        "found": retrieval.found,
        "kept": kept,
        "best_distance": retrieval.best_distance,
        "distances": [source.distance for source in retrieval.sources],
        "threshold": retrieval.threshold,
        "guardrail_triggered": retrieval.guardrail_triggered,
        "cited": None if cited is None else sorted(cited),
        "cited_share": round(len(cited) / kept, 2) if cited is not None and kept else None,
        "question_length": len(question),
    }
    if include_text:
        fields["question"] = question
    retrieval_logger.info("Retrieval", extra={"fields": fields})
