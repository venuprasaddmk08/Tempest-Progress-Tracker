"""
app/routers/health.py
─────────────────────
Liveness and readiness health endpoints.

GET /health/live    — Liveness: app process is running (never touches DB)
GET /health/ready   — Readiness: app + DB connection are healthy

Response shape (200):
{
    "status": "ok",
    "env":    "development"
}

Response shape (503 — readiness only):
{
    "status": "degraded",
    "env":    "development",
    "detail": "database unreachable"
}

Secrets and internal configuration are never exposed.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.dependencies.db import get_db

router = APIRouter(prefix="/health", tags=["Health"])
log = logging.getLogger("tempest.health")


@router.get("/live", summary="Liveness check")
async def liveness() -> JSONResponse:
    """Returns 200 as long as the Python process is alive."""
    return JSONResponse({"status": "ok", "env": settings.APP_ENV})


@router.get("/ready", summary="Readiness check")
async def readiness(db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Returns 200 when the app can reach the database, 503 otherwise."""
    try:
        await db.execute(text("SELECT 1"))
        return JSONResponse({"status": "ok", "env": settings.APP_ENV})
    except Exception as exc:
        log.warning("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={
                "status": "degraded",
                "env": settings.APP_ENV,
                "detail": "database unreachable",
            },
        )

