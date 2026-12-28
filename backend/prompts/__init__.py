"""Prompt templates, kept in text files and versioned.

A version is never edited once it has been released: a change gets a new number, so that the
logs always say which prompt wrote an answer.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ai_types import ChatMessage
from retrieval import Source


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    user: str

    def messages(self, question: str, sources: Sequence[Source]) -> list[ChatMessage]:
        """Rules go into the system message; document text only into the user's message."""
        values = {"{sources}": format_sources(sources), "{question}": question}
        # Both at once: a document that contains "{question}" must not be filled in.
        user = re.sub(r"\{sources\}|\{question\}", lambda name: values[name[0]], self.user)
        return [{"role": "system", "content": self.system}, {"role": "user", "content": user}]


def load_prompt(version: str) -> Prompt:
    folder = Path(__file__).parent
    system, user = (
        (folder / f"{version}_{role}.txt").read_text(encoding="utf-8").strip()
        for role in ("system", "user")
    )
    return Prompt(version, system, user)


def format_sources(sources: Sequence[Source]) -> str:
    return "\n\n".join(
        f"[Chunk {source.number}] {_harmless(source.filename)}"
        + (f", page {source.page}" if source.page else "")
        + f"\n{_harmless(source.text)}"
        for source in sources
    )


def _harmless(text: str) -> str:
    """Document text can't pretend to be another chunk, or to end the sources."""
    text = re.sub(r"\[\s*(chunks?\b[^\[\]]*)\]", r"(\1)", text, flags=re.IGNORECASE)
    return re.sub(r"<\s*/?\s*sources?\s*>|<\|[^|<>]{1,40}\|>", " ", text, flags=re.IGNORECASE)
