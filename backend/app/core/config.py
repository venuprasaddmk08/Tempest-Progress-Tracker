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
        env_file=(".env", "../.env"),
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
    SECRET_KEY: str = "tempest_dev_secret_key_8f3a9e1c2b4d6e8a0f2c4e6a8b0d2f4a"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_SECONDS: int = 900
    REFRESH_TOKEN_EXPIRE_SECONDS: int = 604800

    # ── CORS ─────────────────────────────────────────────
    CORS_ORIGINS: str = ""  # comma-separated; empty → no origins allowed

    # ── Mail & Email Providers ───────────────────────────
    EMAIL_PROVIDER: str = "resend"  # resend | brevo | smtp
    RESEND_API_KEY: str = ""
    RESEND_FROM_EMAIL: str = "onboarding@resend.dev"
    BREVO_API_KEY: str = ""
    BREVO_FROM_EMAIL: str = ""
    MAIL_HOST: str = ""
    MAIL_PORT: int = 587
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = ""
    MAIL_USE_TLS: bool = True

    # ── Email Verification & OTP ─────────────────────────
    REQUIRE_EMAIL_VERIFICATION: bool = False
    OTP_EXPIRY_MINUTES: int = 10
    OTP_RESEND_COOLDOWN_SECONDS: int = 30
    OTP_MAX_ATTEMPTS: int = 5

    # ── Request limits ────────────────────────────────────
    MAX_REQUEST_SIZE_BYTES: int = 1_048_576  # 1 MB

    # ── Computed properties ───────────────────────────────
    @property
    def cors_origins_list(self) -> List[str]:
        if not self.CORS_ORIGINS:
            if self.APP_ENV in ("development", "test"):
                return [
                    "http://localhost:3000",
                    "http://localhost:5173",
                    "http://127.0.0.1:3000",
                    "http://127.0.0.1:5173",
                ]
            return [
                "https://tempest-progress-tracker.vercel.app",
            ]
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if "https://tempest-progress-tracker.vercel.app" not in origins:
            origins.append("https://tempest-progress-tracker.vercel.app")
        return origins

    @property
    def is_testing(self) -> bool:
        return self.APP_ENV == "test"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    # ── Validators ────────────────────────────────────────
    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def sanitize_database_url(cls, v: str) -> str:
        if not v or not isinstance(v, str):
            return v
        v = v.strip()
        if v.startswith("postgres://"):
            v = "postgresql+asyncpg://" + v[len("postgres://"):]
        elif v.startswith("postgresql://"):
            v = "postgresql+asyncpg://" + v[len("postgresql://"):]

        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
        try:
            parsed = urlparse(v)
            if "asyncpg" in parsed.scheme:
                query_params = parse_qs(parsed.query)
                # asyncpg does NOT accept 'channel_binding'
                query_params.pop("channel_binding", None)
                # asyncpg expects 'ssl' parameter instead of 'sslmode'
                if "sslmode" in query_params:
                    mode = query_params.pop("sslmode")
                    if "ssl" not in query_params:
                        query_params["ssl"] = mode
                new_query = urlencode(query_params, doseq=True)
                v = urlunparse(parsed._replace(query=new_query))
        except Exception:
            pass
        return v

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
            if not self.SECRET_KEY or self.SECRET_KEY.startswith("tempest_dev_"):
                raise ValueError(
                    "Production mode requires a production SECRET_KEY. "
                    "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
                )
            has_resend = bool(self.RESEND_API_KEY)
            has_brevo = bool(self.BREVO_API_KEY)
            has_smtp = bool(self.MAIL_HOST and self.MAIL_USERNAME and self.MAIL_PASSWORD)
            if not (has_resend or has_brevo or has_smtp):
                raise ValueError(
                    "Production mode requires at least one email provider configured: "
                    "RESEND_API_KEY, BREVO_API_KEY, or (MAIL_HOST, MAIL_USERNAME, MAIL_PASSWORD)"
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

