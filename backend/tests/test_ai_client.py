"""The real SDK against a fake server, so the requests on the wire are tested too."""

import json
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from typing import Any

import httpx2
import openai
import pytest

from ai_client import EMBEDDING_BATCH, create_ai_client, retry_after
from ai_types import AIClient
from config import Settings
from errors import AppError

Handler = Callable[[httpx2.Request], httpx2.Response]


def make_client(handler: Handler, **overrides: Any) -> AIClient:
    values: dict[str, Any] = {
        "azure_openai_api_key": "test-key",
        "azure_openai_endpoint": "https://unit.example",
        **overrides,
    }
    http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return create_ai_client(Settings(_env_file=None, **values), http_client)


def embedding_reply(request: httpx2.Request) -> httpx2.Response:
    texts = json.loads(request.content)["input"]
    data = [
        {"object": "embedding", "index": i, "embedding": [float(len(text))]}
        for i, text in enumerate(texts)
    ]
    usage = {"prompt_tokens": len(texts), "total_tokens": len(texts)}
    # Out of order on purpose: the index says where each one belongs.
    return httpx2.Response(
        200, json={"object": "list", "model": "m", "data": data[::-1], "usage": usage}
    )


def chat_reply(*texts: str, usage: bool = True, finish: str = "stop") -> httpx2.Response:
    def event(**fields: Any) -> str:
        chunk = {"id": "1", "object": "chat.completion.chunk", "created": 1, "model": "gpt-4o-x"}
        return f"data: {json.dumps({**chunk, 'choices': [], **fields})}\n\n"

    # Azure starts with a chunk that has no choices, for its content filter.
    body = event()
    for text in texts:
        body += event(choices=[{"index": 0, "delta": {"content": text}, "finish_reason": None}])
    body += event(choices=[{"index": 0, "delta": {}, "finish_reason": finish}])
    if usage:
        body += event(usage={"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10})
    headers = {"content-type": "text/event-stream"}
    return httpx2.Response(200, text=body + "data: [DONE]\n\n", headers=headers)


def error_reply(status: int, code: str = "x", **headers: str) -> httpx2.Response:
    body = {"error": {"code": code, "message": "a detail for the log"}}
    return httpx2.Response(status, json=body, headers=headers)


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Records the waits between retries instead of waiting."""
    recorded: list[float] = []

    async def sleep(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr("ai_client.asyncio.sleep", sleep)
    return recorded


async def test_chunks_are_embedded_in_one_call() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return embedding_reply(request)

    result = await make_client(handler).embed(["a", "bb", "ccc"])
    assert result.vectors == [[1.0], [2.0], [3.0]]
    assert (result.tokens, result.model) == (3, "text-embedding-3-small")
    (request,) = requests
    assert request.url.path == "/openai/deployments/text-embedding-3-small/embeddings"
    assert request.url.params["api-version"] == "2024-10-21"
    assert request.headers["api-key"] == "test-key"


async def test_large_documents_are_split_into_batches() -> None:
    sizes: list[int] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sizes.append(len(json.loads(request.content)["input"]))
        return embedding_reply(request)

    result = await make_client(handler).embed(["x"] * (EMBEDDING_BATCH + 1))
    assert sizes == [EMBEDDING_BATCH, 1]
    assert len(result.vectors) == result.tokens == EMBEDDING_BATCH + 1


async def test_chat_streams_text_and_reports_usage() -> None:
    sent: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.update(json.loads(request.content))
        return chat_reply("Hel", "lo")

    stream = await make_client(handler).stream_chat([{"role": "user", "content": "Hi"}])
    assert [text async for text in stream] == ["Hel", "lo"]
    assert stream.usage is not None
    assert (stream.usage.prompt_tokens, stream.usage.completion_tokens) == (7, 3)
    assert (stream.model, stream.finish_reason) == ("gpt-4o-x", "stop")
    assert sent["stream_options"] == {"include_usage": True}
    # gpt-5.1 and other reasoning models refuse these.
    assert "temperature" not in sent
    assert "max_tokens" not in sent
    assert sent["max_completion_tokens"] == 2048


async def test_temperature_is_sent_when_it_is_set() -> None:
    sent: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.update(json.loads(request.content))
        return chat_reply("x", usage=False)

    stream = await make_client(handler, temperature=0).stream_chat([])
    assert [text async for text in stream] == ["x"]
    assert sent["temperature"] == 0
    assert stream.usage is None  # not every server reports it; never guessed


async def test_rate_limit_waits_as_long_as_asked(waits: list[float]) -> None:
    replies = [error_reply(429, **{"retry-after": "7"}), None]

    def handler(request: httpx2.Request) -> httpx2.Response:
        return replies.pop(0) or embedding_reply(request)

    result = await make_client(handler).embed(["a"])
    assert len(result.vectors) == 1
    assert waits == [7.0]


async def test_server_errors_and_dropped_connections_are_retried(waits: list[float]) -> None:
    calls = 0

    def handler(_: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx2.ConnectError("refused")
        return error_reply(500) if calls == 2 else chat_reply("ok")

    stream = await make_client(handler).stream_chat([])
    assert [text async for text in stream] == ["ok"]
    assert waits == [0.5, 1.0]


@pytest.mark.parametrize(
    ("reply", "code", "status", "calls"),
    [
        (error_reply(429), "provider_busy", 503, 3),
        (error_reply(429, **{"retry-after": "600"}), "provider_busy", 503, 1),
        (error_reply(429, "insufficient_quota"), "provider_busy", 503, 1),
        (error_reply(500), "provider_error", 503, 3),
        (error_reply(401), "provider_rejected_key", 503, 1),
        (error_reply(404), "model_not_found", 503, 1),
        (error_reply(400, "content_filter"), "content_filtered", 422, 1),
        (error_reply(400), "provider_error", 503, 1),
    ],
)
async def test_errors_are_reported_without_the_providers_message(
    waits: list[float], reply: httpx2.Response, code: str, status: int, calls: int
) -> None:
    count = 0

    def handler(_: httpx2.Request) -> httpx2.Response:
        nonlocal count
        count += 1
        return httpx2.Response(reply.status_code, content=reply.content, headers=reply.headers)

    with pytest.raises(AppError) as error:
        await make_client(handler).embed(["a"])
    assert (error.value.code, error.value.status, count) == (code, status, calls)
    assert "detail" not in error.value.message


async def test_a_connection_lost_during_the_answer_is_an_app_error() -> None:
    class Broken(httpx2.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield chat_reply("Hel").content.split(b"\n\n")[1] + b"\n\n"
            raise httpx2.ReadError("gone")

    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, stream=Broken(), headers={"content-type": "text/event-stream"})

    stream = await make_client(handler).stream_chat([])
    texts = aiter(stream)
    assert await anext(texts) == "Hel"
    with pytest.raises(AppError) as error:
        await anext(texts)
    assert error.value.code == "provider_unreachable"


def test_retry_after_reads_every_form() -> None:
    def wait(**headers: str) -> float | None:
        response = httpx2.Response(429, headers=headers, request=httpx2.Request("GET", "http://x"))
        return retry_after(openai.RateLimitError("busy", response=response, body=None))

    later = format_datetime(datetime.now(UTC) + timedelta(seconds=20), usegmt=True)
    assert wait(**{"retry-after-ms": "1500"}) == 1.5
    assert wait(**{"retry-after": "3"}) == 3
    assert wait(**{"retry-after": later}) == pytest.approx(20, abs=2)
    assert wait(**{"retry-after": "soon"}) is None
    assert wait() is None


async def test_health_check_is_remembered() -> None:
    paths: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        paths.append(request.url.path)
        return httpx2.Response(200, json={"object": "list", "data": []})

    client = make_client(handler)
    await client.check()
    await client.check()
    await client.close()
    assert paths == ["/openai/models"]


async def test_other_servers_use_their_own_address_and_model() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return chat_reply("ok")

    client = make_client(
        handler,
        ai_provider="openai",
        openai_base_url="http://localhost:11434/v1",
        openai_chat_model="qwen3",
    )
    stream = await client.stream_chat([])
    await stream.close()
    assert str(requests[0].url) == "http://localhost:11434/v1/chat/completions"
    assert json.loads(requests[0].content)["model"] == "qwen3"
