"""
migrations/env.py
─────────────────
Alembic environment driver configured for async SQLAlchemy.

- DATABASE_URL is read from the environment (via app.core.config) so no
  connection string is ever hardcoded here or in alembic.ini.
- All app models must be imported before `run_migrations_offline` /
  `run_migrations_online` so Alembic can detect their metadata.
  Add imports here as new model modules are created in later phases.
"""
from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

# ── Load app settings and Base metadata ───────────────────────────────────────
# Settings are imported first to trigger env-var validation.
from app.core.config import settings
from app.core.database import Base

# Import all model modules so their tables are registered in Base.metadata.
# This block must be updated whenever a new model module is added.
import app.models  # noqa: F401  — triggers all sub-module imports via __init__.py

# ── Alembic config ────────────────────────────────────────────────────────────
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


# ── Offline mode ──────────────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """Run migrations without a live database connection (generates SQL)."""
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=True,  # required for SQLite ALTER TABLE support
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online (async) mode ───────────────────────────────────────────────────────

def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=True,  # required for SQLite ALTER TABLE support
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    async with engine.connect() as conn:
        await conn.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


# ── Entry point ───────────────────────────────────────────────────────────────

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
