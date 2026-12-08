"""Settings read from the environment. Secrets never live in the repository."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    # Read timeout for one chat-completions call. Local Ollama often needs minutes.
    llm_timeout_seconds: float = 600.0
    search_api_url: str = ""
    search_api_key: str = ""
    # Comma-separated list of origins allowed by CORS.
    # localhost and 127.0.0.1 are different origins; Vite prints both.
    frontend_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    database_path: Path = BACKEND_DIR / "data" / "reader.sqlite3"

    @field_validator("frontend_origins")
    @classmethod
    def _no_wildcard(cls, value: str) -> str:
        if "*" in value:
            raise ValueError("FRONTEND_ORIGINS must list explicit origins, not '*'")
        return value

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip().rstrip("/") for o in self.frontend_origins.split(",")]
        return [o for o in origins if o]
