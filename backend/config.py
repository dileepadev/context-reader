"""Settings, read from environment variables and backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

VERSION = "0.0.0"  # set at release, see VERSIONING.md
BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # An empty value in .env means "not set", so the defaults below still apply.
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", env_ignore_empty=True, extra="ignore"
    )

    # Where the models run: Azure OpenAI, any server with an OpenAI-compatible API (OpenAI,
    # Ollama, vLLM, ...), or the offline demo, which needs no account.
    ai_provider: Literal["azure", "openai", "demo"] = "azure"

    azure_openai_api_key: SecretStr = SecretStr("")
    azure_openai_endpoint: str = ""
    azure_openai_deployment_name: str = "gpt-4o"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    # Older stable versions can't report the tokens of a streamed answer.
    azure_openai_api_version: str = "2024-10-21"

    openai_api_key: SecretStr = SecretStr("")
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = ""
    openai_embedding_model: str = "text-embedding-3-small"

    max_output_tokens: int = Field(default=2048, gt=0)
    temperature: float | None = Field(default=None, ge=0, le=2)

    chroma_persist_dir: Path = Path("./chroma_db")
    max_upload_mb: int = Field(default=20, gt=0)

    max_input_length: int = Field(default=1000, gt=0)
    active_prompt_version: str = Field(default="v2", pattern=r"^v\d+$")
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0, le=2)
    cors_origins: str = "http://localhost:3000"
    log_dir: Path = Path("./logs")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_query_text: bool = False
    log_max_bytes: int = Field(default=5_000_000, gt=0)

    @field_validator("chroma_persist_dir", "log_dir")
    @classmethod
    def _inside_backend(cls, path: Path) -> Path:
        """Relative paths start at backend/, wherever the server is started from."""
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1_000_000

    @property
    def distance_threshold(self) -> float:
        """Chunks further away than this are not used."""
        if self.similarity_threshold is not None:
            return self.similarity_threshold
        # The demo only counts shared words, so its distances are larger.
        return 0.9 if self.ai_provider == "demo" else 0.75

    @property
    def chat_model(self) -> str:
        """The name sent as "model". On Azure that is the deployment's name."""
        azure = self.ai_provider == "azure"
        return self.azure_openai_deployment_name if azure else self.openai_chat_model

    @property
    def embedding_model(self) -> str:
        if self.ai_provider == "demo":
            return "demo"
        azure = self.ai_provider == "azure"
        return self.azure_openai_embedding_deployment if azure else self.openai_embedding_model

    @property
    def missing_provider_settings(self) -> list[str]:
        """The settings the chosen provider can't work without and that aren't set."""
        required = {
            "azure": {
                "AZURE_OPENAI_API_KEY": self.azure_openai_api_key.get_secret_value(),
                "AZURE_OPENAI_ENDPOINT": self.azure_openai_endpoint,
            },
            "openai": {"OPENAI_CHAT_MODEL": self.openai_chat_model},
            "demo": {},
        }[self.ai_provider]
        return [name for name, value in required.items() if not value]

    @property
    def allowed_origins(self) -> list[str]:
        """The web app's origins, from a comma-separated list."""
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin]


@lru_cache
def get_settings() -> Settings:
    return Settings()
