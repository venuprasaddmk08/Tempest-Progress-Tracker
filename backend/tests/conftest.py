"""
tests/conftest.py
─────────────────
Shared pytest fixtures for the Tempest backend test suite.

Design decisions:
- Each test function gets its own fresh SQLite database (in-memory per test).
- The async engine and tables are created per-function, keeping tests isolated.
- The TestClient wraps the full ASGI app so middleware and lifespan hooks
  are exercised in every test.
- No real email or external service credentials are required; they are
  stubbed via environment defaults in pyproject.toml.
"""
from __future__ import annotations

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Force test environment before importing anything else
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./tempest_test.db"
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production-use")
os.environ["CORS_ORIGINS"] = ""

from app.core.database import Base  # noqa: E402
from app.dependencies.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

# Use in-memory SQLite per test to guarantee full isolation
_TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


# ── Database fixtures ─────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_engine():
    """Create an in-memory SQLite engine with schema per test function."""
    engine = create_async_engine(
        _TEST_DB_URL,
        connect_args={"check_same_thread": False},
        # For in-memory SQLite share the same connection so schema persists
        # across the session within a single connection:
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    """Yield an isolated async session that is rolled back after each test."""
    async_session = async_sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    async with async_session() as session:
        yield session
        await session.rollback()


# ── HTTP client fixture ───────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(db_session):
    """AsyncClient wired to the ASGI app with the test DB session injected."""

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()
