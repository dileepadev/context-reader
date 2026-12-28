"""An offline stand-in for the model provider: free, needs no account, always the same result.

It finds text by shared words and "answers" by quoting the best matching sentences. That is
enough to try the app and to test everything around the model. It is not a language model.
"""

import asyncio
import hashlib
import math
import re
from collections import Counter
from collections.abc import AsyncIterator, Sequence

from ai_types import ChatMessage, ChatStream, Embeddings, Usage

DIMENSIONS = 1024
STOPWORDS = frozenset(
    [
        "a",
        "about",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "get",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "many",
        "me",
        "much",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "should",
        "so",
        "tell",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


def words(text: str) -> list[str]:
    """Lower-case words without the common ones, with plural and verb endings cut off."""
    found = re.findall(r"\w+", text.lower())
    return [re.sub(r"(?<=\w{3})(ing|ed|es|s)$", "", w) for w in found if w not in STOPWORDS]


def embed_text(text: str) -> list[float]:
    """Counts the words into a fixed number of buckets, scaled to length 1."""
    vector = [0.0] * DIMENSIONS
    for word, count in Counter(words(text)).items():
        digest = hashlib.blake2b(word.encode(), digest_size=4).digest()
        vector[int.from_bytes(digest) % DIMENSIONS] += 1 + math.log(count)
    length = math.sqrt(sum(value * value for value in vector))
    if length == 0:  # nothing to go by: a direction of its own, far from every real text
        vector[0] = length = 1.0
    return [value / length for value in vector]


def write_answer(prompt: str) -> str:
    """Quotes the sentences that share the most words with the question, with their chunk."""
    sources, _, question = prompt.rpartition("Question:")
    asked = set(words(question))
    ranked: list[tuple[int, int, str]] = []
    for number, text in re.findall(
        r"^\[Chunk (\d+)\][^\n]*\n(.*?)(?=^\[Chunk \d+\]|^</sources>|\Z)", sources, re.S | re.M
    ):
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            if shared := len(asked & set(words(sentence))):
                ranked.append((-shared, int(number), sentence.strip()))
    ranked.sort(key=lambda item: item[:2])
    if not ranked:
        return "The documents don't seem to answer that."
    best = [item for item in ranked if item[0] == ranked[0][0]][:2]
    return " ".join(f"{sentence} [Chunk {number}]" for _, number, sentence in best)


class DemoChatStream:
    def __init__(self, answer: str, usage: Usage, delay: float) -> None:
        self._answer = answer
        self._delay = delay
        self.model = "demo"
        self.usage: Usage | None = usage
        self.finish_reason: str | None = "stop"

    async def __aiter__(self) -> AsyncIterator[str]:
        for piece in re.findall(r"\S+\s*", self._answer):
            await asyncio.sleep(self._delay)
            yield piece

    async def close(self) -> None:
        return None


class DemoClient:
    embedding_model = "demo"

    def __init__(self, delay: float = 0.02) -> None:
        self._delay = delay

    async def embed(self, texts: Sequence[str]) -> Embeddings:
        tokens = sum(len(text.split()) for text in texts)
        return Embeddings([embed_text(text) for text in texts], tokens, self.embedding_model)

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> ChatStream:
        answer = write_answer(messages[-1]["content"])
        prompt_words = sum(len(message["content"].split()) for message in messages)
        return DemoChatStream(answer, Usage(prompt_words, len(answer.split())), self._delay)

    async def check(self) -> None:
        return None

    async def close(self) -> None:
        return None
