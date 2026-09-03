"""Application configuration via pydantic-settings.

All secrets and environment-specific values are read from environment variables
or a .env file. Never import this module at module-level in hot paths — use
dependency injection via FastAPI's Depends() instead.
"""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────────────────
    environment: str = "development"
    log_level: str = "INFO"
    secret_key: str = "change-me"

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://rei_user:rei_password@localhost:5432/rei_db"

    @property
    def sync_database_url(self) -> str:
        """Synchronous URL for Alembic migrations."""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── LLM ───────────────────────────────────────────────────────────────────
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536
    llm_model: str = "arcee-ai/trinity-large-preview:free"
    llm_fast_model: str = "arcee-ai/trinity-large-preview:free"

    # ── Scraper ───────────────────────────────────────────────────────────────
    scraper_headless: bool = True
    scraper_slow_mo: int = 0          # ms delay between Playwright actions
    scraper_timeout_ms: int = 30_000  # page/element timeout
    scraper_builders: str = "brigade,prestige"

    # ── Telegram Bot ──────────────────────────────────────────────────────────
    telegram_bot_token: str = ""
    # Comma-separated Telegram user IDs allowed to use the bot.
    # Leave empty to allow all users.
    telegram_allowed_users: str = ""
    # URL the bot uses to reach the FastAPI backend.
    # In Docker: http://backend:8000  |  Local dev: http://localhost:8000
    backend_internal_url: str = "http://localhost:8000"

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {allowed}")
        return upper

    @property
    def builder_list(self) -> list[str]:
        return [b.strip() for b in self.scraper_builders.split(",") if b.strip()]

    @property
    def telegram_allowed_users_list(self) -> list[str]:
        """Parsed list of allowed Telegram user ID strings."""
        return [u.strip() for u in self.telegram_allowed_users.split(",") if u.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()
