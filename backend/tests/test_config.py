from pathlib import Path

import pytest

from config import BASE_DIR, Settings


def test_relative_paths_start_at_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHROMA_PERSIST_DIR", "./somewhere")
    assert Settings(_env_file=None).chroma_persist_dir == BASE_DIR / "somewhere"


def test_absolute_paths_are_kept(tmp_path: Path) -> None:
    assert Settings(_env_file=None, log_dir=tmp_path).log_dir == tmp_path


def test_origins_are_split_and_cleaned() -> None:
    settings = Settings(_env_file=None, cors_origins="http://localhost:3000/, https://a.example")
    assert settings.allowed_origins == ["http://localhost:3000", "https://a.example"]


def test_an_empty_value_means_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "")
    assert Settings(_env_file=None).log_level == "INFO"


def test_the_example_file_is_valid() -> None:
    Settings(_env_file=BASE_DIR / ".env.example")
