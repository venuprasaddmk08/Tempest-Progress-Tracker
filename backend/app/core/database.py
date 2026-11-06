"""
app/core/database.py
────────────────────
Async SQLAlchemy 2.x engine, session factory, and base model class.

Production:  Set DATABASE_URL to postgresql+asyncpg://...
Development: Default SQLite via aiosqlite (auto-created on first run)
Tests:       Override DATABASE_URL to sqlite+aiosqlite:///./test.db
             (or in-memory if supported)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator
from uuid import uuid4

from sqlalchemy import DateTime, String, func, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import settings


def _make_engine(url: str):
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        return create_async_engine(
            url,
            echo=settings.APP_ENV == "development",
            connect_args=connect_args,
            pool_pre_ping=True,
        )

    # High-performance async connection pool for production PostgreSQL (Neon)
    return create_async_engine(
        url,
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        pool_recycle=300,
        pool_timeout=15.0,
    )


engine = _make_engine(settings.DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


class Base(DeclarativeBase):
    """
    Base model with standard columns for every table:

    - id          UUID primary key (internal; never expose directly)
    - created_at  UTC timestamp set on insert
    - updated_at  UTC timestamp updated on every write
    - deleted_at  Soft-delete marker; NULL means the row is active
    """

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        index=True,
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

