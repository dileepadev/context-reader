import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from samples import make_docx, make_pdf

from config import Settings
from demo_client import DemoClient
from errors import AppError
from main import create_app


def upload(client: TestClient, filename: str, data: bytes) -> Response:
    return client.post("/upload", files={"file": (filename, data)})


def test_every_format_can_be_uploaded_and_is_listed(client: TestClient) -> None:
    assert client.get("/documents").json() == []
    for filename, data, pages in [
        ("a.pdf", make_pdf("Hello", "World"), 2),
        ("b.docx", make_docx("Hello from Word"), None),
        ("c.txt", b"Hello from a text file", None),
    ]:
        response = upload(client, filename, data)
        assert response.status_code == 201, response.text
        document = response.json()
        assert (document["filename"], document["pages"]) == (filename, pages)
        assert document["chunks"] == (pages or 1)
        assert document in client.get("/documents").json()
    assert len(client.get("/documents").json()) == 3


def test_the_same_file_is_stored_once(client: TestClient) -> None:
    first = upload(client, "a.txt", b"Same content")
    second = upload(client, "copy.txt", b"Same content")
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json() == second.json()
    assert len(client.get("/documents").json()) == 1


@pytest.mark.parametrize("data", [b"  \n ", make_pdf("", "")])
def test_files_without_text_are_refused(client: TestClient, data: bytes) -> None:
    response = upload(client, "a.pdf" if data.startswith(b"%PDF") else "a.txt", data)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "no_text"


def test_large_files_are_refused(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"max_upload_mb": 1}))) as client:
        # Just over the limit passes the header check and is caught by the exact one.
        for size in (1_000_001, 3_000_000):
            response = upload(client, "a.txt", b"x" * size)
            assert response.status_code == 413
            assert response.json()["error"]["message"] == "This file is larger than 1 MB."
        chunked = client.post("/upload", content=iter([b"x"]))
        assert chunked.status_code == 411
        assert client.get("/documents").json() == []


def test_a_failed_embedding_stores_nothing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_: object) -> None:
        raise AppError(503, "provider_busy", "Try again.")

    with monkeypatch.context() as patch:
        patch.setattr(DemoClient, "embed", broken)
        assert upload(client, "a.txt", b"Hello").status_code == 503
    assert client.get("/documents").json() == []
    assert upload(client, "a.txt", b"Hello").status_code == 201


def test_a_missing_file_is_reported(client: TestClient) -> None:
    response = client.post("/upload", data={"other": "x"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_the_tokens_are_logged_but_not_the_text(client: TestClient, tmp_path: Path) -> None:
    upload(client, "a.txt", b"Confidential sentence")
    log = (tmp_path / "logs" / "app.jsonl").read_text()
    assert "Confidential" not in log
    entries = [json.loads(line) for line in log.splitlines()]
    assert any(e.get("endpoint") == "/upload" and e.get("tokens_used", 0) > 0 for e in entries)
