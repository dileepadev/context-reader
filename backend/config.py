"""Settings, read from environment variables and backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

VERSION = "0.0.0"  # set at release, see VERSIONING.md
BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # An empty value in .env means "not set", so the defaults below still apply.
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", env_ignore_empty=True, extra="ignore"
    )

    chroma_persist_dir: Path = Path("./chroma_db")
    cors_origins: str = "http://localhost:3000"
    log_dir: Path = Path("./logs")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_max_bytes: int = Field(default=5_000_000, gt=0)

    @field_validator("chroma_persist_dir", "log_dir")
    @classmethod
    def _inside_backend(cls, path: Path) -> Path:
        """Relative paths start at backend/, wherever the server is started from."""
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @property
    def allowed_origins(self) -> list[str]:
        """The web app's origins, from a comma-separated list."""
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin]


@lru_cache
def get_settings() -> Settings:
    return Settings()
