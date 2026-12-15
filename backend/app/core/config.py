"""Environment-based configuration for JUSTICE AI.

All secrets come from environment variables (see .env.example). Nothing here
is ever sent to the frontend.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT_DIR / ".env"), extra="ignore")

    APP_NAME: str = "JUSTICE AI"
    ENV: str = Field("development", description="development | test | production")
    SECRET_KEY: str = "change-me-in-production-please-use-64-random-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    DATABASE_URL: str = f"sqlite:///{ROOT_DIR / 'justice_ai.db'}"
    USE_PGVECTOR: bool = False

    # GenAI
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBED_MODEL: str = "gemini-embedding-001"
    EMBED_DIM: int = 768
    AI_TIMEOUT_SECONDS: int = 60
    RAG_TOP_K: int = 5

    # Files
    UPLOAD_DIR: str = str(ROOT_DIR / "uploads")
    MAX_UPLOAD_MB: int = 15
    OCR_LANGS: str = "eng+urd"

    # Email
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "JUSTICE AI <no-reply@justice-ai.local>"
    SMTP_TLS: bool = True

    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8080"

    # Rate limiting (requests per window per client)
    RATE_LIMIT_AUTH: int = 20
    RATE_LIMIT_AI: int = 30
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Data retention (days, 0 = keep). Applied by the daily maintenance job.
    RETENTION_DRAFT_DAYS: int = 180
    RETENTION_CONVERSATION_DAYS: int = 0
    RETENTION_AI_USAGE_LOG_DAYS: int = 365

    # Seed sample accounts + sample data (clearly flagged as demo content)
    SEED_DEMO_DATA: bool = True

    @field_validator("SECRET_KEY")
    @classmethod
    def _secret_len(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v

    @property
    def ai_live(self) -> bool:
        return bool(self.GEMINI_API_KEY)

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.SMTP_HOST)

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.SECRET_KEY.startswith(("change-me", "replace-with")):
        raise RuntimeError("Refusing to start in production with the default SECRET_KEY")
    Path(s.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    return s
