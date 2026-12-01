"""Centralized application configuration via environment variables.

No secrets are ever hard-coded: values are read from the environment
(optionally from a local `.env` file, never committed).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "LONEWOLF CALL TRACE"
    APP_VERSION: str = "0.2.1"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # CORS: restrictive by default. Extend via comma-separated origins.
    CORS_ORIGINS: str = ""

    # --- Database (FASE 2) ---
    # SQLite for dev/test, PostgreSQL for production. No default password.
    DATABASE_URL: str = "sqlite:///./lonewolf.db"

    # Bearer tokens mapped to owner ids: "token:owner_id,token2:owner2".
    # Empty = data endpoints disabled. Never logged, never committed.
    OWNER_TOKENS: str = ""

    # Authentication abuse protection (per application process).
    AUTH_FAILURE_LIMIT: int = 5
    AUTH_LOCKOUT_SECONDS: int = 300

    # Retention policy: delete owner data older than N days.
    # Empty/0 = retention disabled (no automatic deletion).
    RETENTION_DAYS: int = 0

    # Dev convenience only: create tables on startup (SQLite/dev).
    # Production must use Alembic migrations.
    CREATE_TABLES_ON_STARTUP: bool = True

    # Optional Mistral AI provider.
    MISTRAL_API_KEY: str = ""
    MISTRAL_MODEL: str = "mistral-large-latest"
    MISTRAL_TIMEOUT_SECONDS: int = 45

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def cors_origins(self) -> list[str]:
        raw = self.CORS_ORIGINS.strip()
        if not raw:
            # Restrictive default: same-origin requests only (no wildcard).
            return []
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def owner_token_map(self) -> dict[str, str]:
        """Parse OWNER_TOKENS into {token: owner_id}. Malformed entries are skipped."""
        mapping: dict[str, str] = {}
        for pair in self.OWNER_TOKENS.split(","):
            pair = pair.strip()
            if not pair:
                continue
            if ":" not in pair:
                continue
            token, owner_id = pair.split(":", 1)
            token, owner_id = token.strip(), owner_id.strip()
            if token and owner_id:
                mapping[token] = owner_id
        return mapping


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance."""
    return Settings()
