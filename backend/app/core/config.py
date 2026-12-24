from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[2]
Mode = Literal["sample", "local", "hybrid"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND / ".env", env_file_encoding="utf-8", extra="ignore"
    )
    search_mode: Mode = "sample"
    database_url: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    hybrid_entrypoint: str = ""
    corpus_path: str = ""
    cors_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    @property
    def origins(self) -> list[str]:
        origins = [s.strip() for s in self.cors_origins.split(",") if s.strip()]
        if any("*" in s or not s.startswith(("https://", "http://")) for s in origins):
            raise ValueError("Set CORS_ORIGINS to explicit web origins.")
        return origins
