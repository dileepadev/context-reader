"""What the rest of the app needs from a model provider."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol, TypedDict


class ChatMessage(TypedDict):
    role: str
    content: str


@dataclass(frozen=True)
class Embeddings:
    vectors: list[list[float]]
    tokens: int
    model: str


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    completion_tokens: int


class ChatStream(Protocol):
    """An answer being written. The other fields are complete once the text has ended."""

    model: str
    usage: Usage | None
    finish_reason: str | None

    def __aiter__(self) -> AsyncIterator[str]: ...
    async def close(self) -> None: ...


class AIClient(Protocol):
    embedding_model: str

    async def embed(self, texts: Sequence[str]) -> Embeddings: ...
    async def stream_chat(self, messages: Sequence[ChatMessage]) -> ChatStream: ...
    async def check(self) -> None: ...
    async def close(self) -> None: ...
