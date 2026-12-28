import json
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import Settings
from demo_client import DemoClient
from errors import AppError
from main import AI, create_app
from store import DocumentStore


def log_lines(settings: Settings) -> list[dict[str, Any]]:
    text = (settings.log_dir / "app.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def request_lines(settings: Settings) -> list[dict[str, Any]]:
    return [line for line in log_lines(settings) if line["message"] == "Request"]


def test_health_is_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["checks"]["chromadb"] == "ok"


def test_health_is_503_when_chromadb_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(_: DocumentStore) -> None:
        raise OSError("disk gone")

    monkeypatch.setattr(DocumentStore, "check", broken)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["checks"]["chromadb"] == "unavailable"
    assert client.get("/health/live").status_code == 200


def test_every_request_is_logged_as_json(client: TestClient, settings: Settings) -> None:
    response = client.get("/health/live?secret=hello")
    (line,) = request_lines(settings)
    assert line["request_id"] == response.headers["x-request-id"]
    assert line["endpoint"] == "/health/live"
    assert line["status"] == 200
    assert line["latency_ms"] > 0
    assert {"tokens_used", "prompt_version", "guardrail_triggered"} <= line.keys()
    assert "hello" not in (settings.log_dir / "app.jsonl").read_text(encoding="utf-8")


def test_unknown_routes_answer_in_json(client: TestClient) -> None:
    response = client.get("/nothing-here")
    assert response.status_code == 404
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


@pytest.fixture
def failing_app(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/app-error")
    async def app_error() -> None:
        raise AppError(409, "busy", "Try later.")

    @app.get("/crash")
    async def crash() -> None:
        raise ValueError("a secret detail")

    @app.get("/number")
    async def number(value: int) -> int:
        return value

    return app


def test_errors_share_one_format(failing_app: FastAPI, settings: Settings) -> None:
    origin = {"Origin": "http://localhost:3000"}
    with TestClient(failing_app, raise_server_exceptions=False) as client:
        busy = client.get("/app-error")
        crash = client.get("/crash", headers=origin)
        invalid = client.get("/number?value=x")
    assert (busy.status_code, busy.json()["error"]["code"]) == (409, "busy")
    assert (invalid.status_code, invalid.json()["error"]["code"]) == (422, "invalid_request")
    assert invalid.json()["error"]["message"].startswith("value: ")
    # A crash tells the caller nothing but its ID; the details are in the log.
    assert (crash.status_code, crash.json()["error"]["code"]) == (500, "internal_error")
    assert "secret" not in crash.text
    assert crash.headers["access-control-allow-origin"] == origin["Origin"]
    logged = [line for line in log_lines(settings) if "exception" in line]
    assert "a secret detail" in logged[0]["exception"]
    assert logged[0]["request_id"] == crash.json()["error"]["request_id"]


def test_only_the_web_app_may_call_from_a_browser(client: TestClient) -> None:
    allowed = client.get("/health/live", headers={"Origin": "http://localhost:3000"})
    other = client.get("/health/live", headers={"Origin": "https://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in other.headers


def test_health_reports_a_failing_provider(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(_: DemoClient) -> None:
        raise AppError(503, "provider_unreachable", "No.")

    monkeypatch.setattr(DemoClient, "check", broken)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["checks"] == {"chromadb": "ok", "ai_provider": "provider_unreachable"}


def test_the_server_starts_without_credentials(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"ai_provider": "azure"}))

    @app.get("/needs-ai")
    async def needs_ai(ai: AI) -> str:
        return ai.embedding_model

    with TestClient(app) as client:
        health = client.get("/health")
        response = client.get("/needs-ai")
    assert health.status_code == 503
    assert health.json()["checks"]["ai_provider"] == "not configured"
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "provider_not_configured"
    assert "AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT" in response.json()["error"]["message"]
