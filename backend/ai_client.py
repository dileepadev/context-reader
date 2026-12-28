"""The model provider: embeddings and streamed chat, for Azure OpenAI and compatible servers.

One client is created at startup and shared by every request. Failures leave this module as
AppError, with a message that is safe to show; the provider's own message is only logged.
"""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Sequence
from contextlib import contextmanager
from email.utils import parsedate_to_datetime
from typing import TypeVar, cast

import httpx2
import openai
from openai import AsyncAzureOpenAI, AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from ai_types import AIClient, ChatMessage, ChatStream, Embeddings, Usage
from config import Settings
from demo_client import DemoClient
from errors import AppError
from logging_config import logger

# The API takes 2,048 texts and 300,000 tokens per call. A chunk is at most 1,000 characters,
# so 256 of them stay below both limits in any language.
EMBEDDING_BATCH = 256
MAX_ATTEMPTS = 3
MAX_WAIT_SECONDS = 30.0  # a longer retry-after is reported to the user instead of waited for
HEALTH_CACHE_SECONDS = 60.0

T = TypeVar("T")


def retry_after(error: openai.APIStatusError) -> float | None:
    """Seconds the provider asks to wait, from any of the forms it uses."""
    headers = error.response.headers
    try:
        if "retry-after-ms" in headers:
            return max(0.0, float(headers["retry-after-ms"]) / 1000)
        value = headers["retry-after"]
        if value.replace(".", "", 1).isdigit():
            return float(value)
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (KeyError, ValueError):
        return None


async def with_retry(operation: str, call: Callable[[], Awaitable[T]]) -> T:
    """Retries what is worth retrying: rate limits, dropped connections and server errors."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await call()
        except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError) as e:
            wait: float | None = 0.5 * 2 ** (attempt - 1)
            if isinstance(e, openai.RateLimitError):
                wait = None if e.code == "insufficient_quota" else retry_after(e) or 2.0**attempt
            if attempt == MAX_ATTEMPTS or wait is None or wait > MAX_WAIT_SECONDS:
                raise
            fields = {"operation": operation, "attempt": attempt, "wait_seconds": round(wait, 2)}
            logger.warning(
                "Retrying the model provider",
                extra={"fields": {**fields, "error": type(e).__name__}},
            )
            await asyncio.sleep(wait)
    raise AssertionError("unreachable")


@contextmanager
def provider_errors(operation: str) -> Iterator[None]:
    """Turns the provider's errors into ones the API can report."""
    try:
        yield
    except openai.APIError as error:
        logger.error(
            "Model provider error",
            extra={
                "fields": {
                    "operation": operation,
                    "error": type(error).__name__,
                    "status_code": getattr(error, "status_code", None),
                    "code": error.code,
                    "detail": error.message[:500],
                }
            },
        )
        raise _app_error(error) from error


def _app_error(error: openai.APIError) -> AppError:
    if error.code == "content_filter":
        return AppError(
            422, "content_filtered", "The model provider's content filter refused this request."
        )
    if isinstance(error, openai.RateLimitError):
        return AppError(
            503, "provider_busy", "The model provider is over its limit. Try again in a minute."
        )
    if isinstance(error, openai.AuthenticationError | openai.PermissionDeniedError):
        return AppError(
            503, "provider_rejected_key", "The model provider rejected the server's API key."
        )
    if isinstance(error, openai.NotFoundError):
        return AppError(
            503,
            "model_not_found",
            "The model provider doesn't know the configured model. Check its name in the settings.",
        )
    if isinstance(error, openai.APIConnectionError):
        return AppError(
            503, "provider_unreachable", "The model provider can't be reached. Try again shortly."
        )
    return AppError(503, "provider_error", "The model provider returned an error. Try again.")


class OpenAIChatStream:
    def __init__(
        self, stream: openai.AsyncStream[openai.types.chat.ChatCompletionChunk], model: str
    ) -> None:
        self._stream = stream
        self.model = model  # until the provider says which version it is
        self.usage: Usage | None = None
        self.finish_reason: str | None = None

    async def __aiter__(self) -> AsyncIterator[str]:
        with provider_errors("chat"):
            async for chunk in self._stream:
                self.model = chunk.model or self.model
                if chunk.usage:  # sent once, in a last chunk without choices
                    self.usage = Usage(chunk.usage.prompt_tokens, chunk.usage.completion_tokens)
                if chunk.choices:
                    self.finish_reason = chunk.choices[0].finish_reason or self.finish_reason
                    if text := chunk.choices[0].delta.content:
                        yield text

    async def close(self) -> None:
        """Ends the request, so an answer nobody reads isn't written (or paid for)."""
        await self._stream.close()


class OpenAIClient:
    def __init__(self, client: AsyncOpenAI, settings: Settings) -> None:
        self._client = client
        self.chat_model = settings.chat_model
        self.embedding_model = settings.embedding_model
        self._max_output_tokens = settings.max_output_tokens
        # Reasoning models such as gpt-5.1 may reject a temperature, so it is only sent when set.
        self._temperature = openai.omit if settings.temperature is None else settings.temperature
        self._healthy_until = 0.0

    async def embed(self, texts: Sequence[str]) -> Embeddings:
        vectors: list[list[float]] = []
        tokens = 0
        model = self.embedding_model
        with provider_errors("embeddings"):
            for start in range(0, len(texts), EMBEDDING_BATCH):
                batch = list(texts[start : start + EMBEDDING_BATCH])

                async def call(batch: list[str] = batch) -> openai.types.CreateEmbeddingResponse:
                    return await self._client.embeddings.create(
                        input=batch, model=self.embedding_model, encoding_format="float"
                    )

                response = await with_retry("embeddings", call)
                vectors += [item.embedding for item in sorted(response.data, key=lambda d: d.index)]
                model = response.model or model  # on Azure ours is the deployment's name
                tokens += response.usage.prompt_tokens if response.usage else 0
        return Embeddings(vectors, tokens, model)

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> ChatStream:
        """Returns once the provider has accepted the request; the text follows as it is written."""

        async def call() -> openai.AsyncStream[openai.types.chat.ChatCompletionChunk]:
            return await self._client.chat.completions.create(
                model=self.chat_model,
                messages=cast(list[ChatCompletionMessageParam], messages),
                max_completion_tokens=self._max_output_tokens,
                temperature=self._temperature,
                stream=True,
                stream_options={"include_usage": True},
            )

        with provider_errors("chat"):
            return OpenAIChatStream(await with_retry("chat", call), self.chat_model)

    async def check(self) -> None:
        """Lists the models, which is free. A good result is remembered for a minute."""
        if time.monotonic() < self._healthy_until:
            return
        with provider_errors("health"):
            await self._client.models.list(timeout=5)
        self._healthy_until = time.monotonic() + HEALTH_CACHE_SECONDS

    async def close(self) -> None:
        await self._client.close()


def create_ai_client(settings: Settings, http_client: httpx2.AsyncClient | None = None) -> AIClient:
    """The client for AI_PROVIDER. Settings.missing_provider_settings must be empty."""
    if settings.ai_provider == "demo":
        return DemoClient()
    # Retries are ours (with_retry), so they are logged and don't multiply with the SDK's.
    timeout = httpx2.Timeout(60, connect=5)
    if settings.ai_provider == "azure":
        client: AsyncOpenAI = AsyncAzureOpenAI(
            api_key=settings.azure_openai_api_key.get_secret_value(),
            azure_endpoint=settings.azure_openai_endpoint,
            api_version=settings.azure_openai_api_version,
            max_retries=0,
            timeout=timeout,
            http_client=http_client,
        )
    else:
        client = AsyncOpenAI(
            # Local servers such as Ollama need no key, but the SDK insists on one.
            api_key=settings.openai_api_key.get_secret_value() or "not-needed",
            base_url=settings.openai_base_url,
            max_retries=0,
            timeout=timeout,
            http_client=http_client,
        )
    return OpenAIClient(client, settings)
