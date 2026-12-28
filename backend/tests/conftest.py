from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from config import Settings
from main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings that ignore the developer's own .env and write to a temporary folder."""
    return Settings(
        _env_file=None,
        ai_provider="demo",
        chroma_persist_dir=tmp_path / "chroma",
        log_dir=tmp_path / "logs",
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), raise_server_exceptions=False) as test_client:
        yield test_client
