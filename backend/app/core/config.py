"""
app/core/config.py
──────────────────
Centralised environment-variable configuration using pydantic-settings.
All required variables are validated at import time; the app refuses to
start if any are absent or invalid, printing the missing name without
revealing secret values.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────
    APP_ENV: str = "development"
    APP_BASE_URL: str = "http://localhost:8000"
    API_V1_PREFIX: str = "/api/v1"

    # ── Database ──────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./tempest_dev.db"

    # ── Security ─────────────────────────────────────────
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_SECONDS: int = 900
    REFRESH_TOKEN_EXPIRE_SECONDS: int = 604800

    # ── CORS ─────────────────────────────────────────────
    CORS_ORIGINS: str = ""  # comma-separated; empty → no origins allowed

    # ── Mail ─────────────────────────────────────────────
    MAIL_HOST: str = ""
    MAIL_PORT: int = 587
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = ""
    MAIL_USE_TLS: bool = True

    # ── Request limits ────────────────────────────────────
    MAX_REQUEST_SIZE_BYTES: int = 1_048_576  # 1 MB

    # ── Computed properties ───────────────────────────────
    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_testing(self) -> bool:
        return self.APP_ENV == "test"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    # ── Validators ────────────────────────────────────────
    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_set(cls, v: str) -> str:
        if v in ("", "CHANGE_ME_generate_a_32_byte_hex_secret"):
            raise ValueError(
                "SECRET_KEY must be set to a secure random value. "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        return v

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.is_production:
            missing = []
            if not self.MAIL_HOST:
                missing.append("MAIL_HOST")
            if not self.MAIL_USERNAME:
                missing.append("MAIL_USERNAME")
            if not self.MAIL_PASSWORD:
                missing.append("MAIL_PASSWORD")
            if missing:
                raise ValueError(
                    f"Production mode requires these variables to be set: {', '.join(missing)}"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance. Fails fast on bad configuration."""
    try:
        return Settings()
    except Exception as exc:
        # Print actionable error WITHOUT revealing any secret values
        print(f"[CONFIG ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


settings = get_settings()

