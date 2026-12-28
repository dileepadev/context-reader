"""Streams an answer as Server-Sent Events.

sources   the chunks the answer is based on, sent before the first word
token     a piece of the answer
done      citations, tokens and cost; always the last event of a complete answer
error     what went wrong, instead of `done`
"""

import json
import re
import time
from collections.abc import AsyncIterator, Collection
from dataclasses import asdict
from typing import Any

import anyio
from fastapi.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from ai_types import AIClient, ChatStream
from cost_tracker import ModelCall, RequestCost, record_cost
from errors import AppError, error_body
from evaluation import log_retrieval
from logging_config import add_to_request_log, current_request_id, logger
from prompts import Prompt
from retrieval import RetrievalResult

NO_DOCUMENTS = "There are no documents yet. Upload one, then ask again."
NOTHING_FOUND = "I don't have enough information in your documents to answer that."


def find_citations(text: str, numbers: Collection[int]) -> list[int]:
    """The sources an answer cites, in order of appearance.

    Models also write [Chunks 1, 3] or [Chunk 1 and 3]. A number without a source is left out.
    """
    cited: list[int] = []
    for group in re.findall(r"\[\s*chunks?\s+([^\[\]]{1,60})\]", text, re.IGNORECASE):
        cited += [int(number) for number in re.findall(r"\d{1,3}", group)]
    return [number for number in dict.fromkeys(cited) if number in numbers]


def format_event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class Answer:
    """One question from its sources to its log entries, however it ends."""

    def __init__(
        self,
        question: str,
        result: RetrievalResult,
        prompt: Prompt,
        *,
        started: float,  # time.perf_counter() when the request came in
        log_question: bool,
    ) -> None:
        self._question = question
        self._retrieval = result.retrieval
        self._embedding = result.embedding
        self._prompt = prompt
        self._log_question = log_question
        self._started = started
        self._stream: ChatStream | None = None
        self._text = ""
        self._outcome = "failed"
        self._cost: RequestCost | None = None

    async def open(self, ai: AIClient) -> None:
        """Asks the model, unless there is nothing to answer from."""
        if self._retrieval.sources:
            messages = self._prompt.messages(self._question, self._retrieval.sources)
            try:
                self._stream = await ai.stream_chat(messages)
            except AppError:
                await self.close()
                raise
        self._outcome = "disconnected"  # until we know better

    async def events(self) -> AsyncIterator[str]:
        sources = [asdict(source) for source in self._retrieval.sources]
        yield format_event("sources", {"sources": sources})
        try:
            async for text in self._pieces():
                self._text += text
                yield format_event("token", {"text": text})
            self._check_ending()
        except AppError as error:
            self._outcome = "failed"
            yield format_event("error", error_body(error.code, error.message)["error"])
            return
        except Exception:
            logger.exception("The answer failed")
            self._outcome = "failed"
            message = "Something went wrong on the server. Try again."
            yield format_event("error", error_body("internal_error", message)["error"])
            return
        self._outcome = "answered" if self._stream else "fallback"
        yield format_event("done", self._summary())

    async def _pieces(self) -> AsyncIterator[str]:
        if self._stream is None:
            yield NOTHING_FOUND if self._retrieval.found else NO_DOCUMENTS
            return
        async for text in self._stream:
            yield text

    def _check_ending(self) -> None:
        if self._stream and self._stream.finish_reason == "content_filter":
            raise AppError(
                422, "content_filtered", "The model provider's content filter stopped this answer."
            )
        if not self._text.strip():
            # Reasoning models can use up MAX_OUTPUT_TOKENS before the first word.
            raise AppError(503, "empty_answer", "The model returned no answer. Try again.")

    def _citations(self) -> list[int]:
        return find_citations(self._text, [source.number for source in self._retrieval.sources])

    def _summary(self) -> dict[str, Any]:
        stream = self._stream
        return {
            "request_id": current_request_id(),
            "citations": self._citations(),
            "guardrail_triggered": self._retrieval.guardrail_triggered,
            "truncated": stream is not None and stream.finish_reason == "length",
            "model": stream.model if stream else None,
            "prompt_version": self._prompt.version if stream else None,
            "latency_ms": round((time.perf_counter() - self._started) * 1000),
            "usage": asdict(self._record()),
        }

    def _record(self) -> RequestCost:
        """Writes the log entries, once."""
        if self._cost is None:
            chat = None
            if self._stream:
                # Without usage (a client that left, or a server that doesn't report it) the
                # tokens and the cost are logged as unknown.
                usage = self._stream.usage
                chat = ModelCall(
                    self._stream.model,
                    usage.prompt_tokens if usage else None,
                    usage.completion_tokens if usage else None,
                )
            self._cost = record_cost(self._embedding, chat)
            log_retrieval(
                self._question,
                self._retrieval,
                cited=self._citations() if self._outcome == "answered" else None,
                include_text=self._log_question,
            )
            add_to_request_log(
                prompt_version=self._prompt.version if self._stream else None,
                guardrail_triggered=self._retrieval.guardrail_triggered,
                outcome=self._outcome,
            )
        return self._cost

    async def close(self) -> None:
        """Stops the model if it is still writing, and logs what hasn't been logged."""
        try:
            if self._stream:
                await self._stream.close()
        finally:
            self._record()


class AnswerResponse(StreamingResponse):
    def __init__(self, answer: Answer) -> None:
        # no-transform and X-Accel-Buffering keep proxies from collecting the whole answer.
        headers = {"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"}
        super().__init__(answer.events(), media_type="text/event-stream", headers=headers)
        self._answer = answer

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            # When the client has left, this task is being cancelled: finish the clean-up first.
            with anyio.CancelScope(shield=True):
                await self._answer.close()
