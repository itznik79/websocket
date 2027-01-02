"""Application settings, loaded from environment variables (never hardcoded).

Uses pydantic-settings so every config value is validated and typed. Values come from the process
environment or a local ``.env`` file. Secrets must never be committed — see ``.env.example``.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Single source of truth: the monorepo-root .env (apps/backend/app/config.py -> parents[3] = root).
# Shared with the Next.js frontend; there are no per-app .env files.
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Typed, validated application configuration."""

    model_config = SettingsConfigDict(
        env_file=str(_ROOT_ENV),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Runtime
    app_name: str = "chat-backend"
    environment: Literal["development", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Infrastructure (used from Phase 2+; present now so config is complete).
    # Default matches docker-compose.yml so local dev works out of the box.
    database_url: str = "postgresql+asyncpg://chat:chat@localhost:5544/chat"
    redis_url: str = "redis://localhost:6399/0"

    # CORS: the frontend origin(s) allowed to call this API.
    cors_origins: list[str] = ["http://localhost:3000"]

    # Clerk auth. Secret key calls Clerk's Backend API; issuer anchors JWT verification.
    clerk_secret_key: str = ""
    clerk_issuer: str = ""

    @property
    def clerk_jwks_url(self) -> str:
        """JWKS endpoint derived from the issuer (where Clerk publishes its public keys)."""
        return f"{self.clerk_issuer.rstrip('/')}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (built once per process)."""
    return Settings()
