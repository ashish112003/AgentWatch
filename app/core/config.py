"""
app/core/config.py
──────────────────
Centralised configuration using Pydantic Settings v2.

All environment variables are declared here with types and defaults.
Pydantic automatically reads from the .env file AND the OS environment,
so the app never needs scattered os.getenv() calls.

Usage anywhere in the codebase:
    from app.core.config import settings
    print(settings.GROQ_API_KEY)
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # ── Pydantic Settings config ─────────────────────────────────────
    # model_config tells Pydantic where to find the .env file and how
    # to handle case sensitivity (env vars are case-insensitive by default).
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Groq / AI ────────────────────────────────────────────────────
    GROQ_API_KEY: str = "not_set"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # ── JWT ──────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "dev_secret_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Database ─────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./agentwatch.db"

    # ── App ──────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache()
def get_settings() -> Settings:
    """
    Return a cached Settings singleton.

    Using lru_cache means the .env file is read exactly once at startup,
    not on every import.  Tests can override this by calling
    get_settings.cache_clear() before patching environment variables.
    """
    return Settings()


# Module-level singleton — import this throughout the app.
settings = get_settings()