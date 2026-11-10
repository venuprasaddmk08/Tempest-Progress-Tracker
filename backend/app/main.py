"""
app/main.py
───────────
Application factory for Tempest Progress Tracker backend.

Responsibilities:
- Create and configure the FastAPI app
- Register CORS middleware (env-driven, restrictive by default)
- Register security-headers middleware (X-Content-Type-Options, X-Frame-Options, etc.)
- Register request-ID middleware (X-Request-ID header)
- Register request-size-limit middleware
- Register error handlers for HTTP exceptions, validation errors, and unhandled errors
- Mount the API v1 router
- Configure structured logging on startup
- Run database table creation in development (Alembic handles production migrations)
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging, new_request_id, request_id_var
from app.routers import (
    analytics,
    announcements,
    assignments,
    attendance,
    auth,
    class_group,
    dashboard,
    exams,
    goals,
    health,
    leave,
    marks,
    notifications,
    timer,
    timetable,
    todos,
)

log = logging.getLogger("tempest.main")


# ── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging("DEBUG" if settings.APP_ENV == "development" else "INFO")
    log.info("Tempest Progress Tracker starting", extra={"env": settings.APP_ENV})

    # Ensure all tables exist in database as an automatic safeguard
    try:
        import app.models  # noqa: F401 — registers all ORM tables in Base.metadata
        from app.core.database import Base, engine
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        log.info("Database tables ensured")
    except Exception as e:
        log.warning(f"Could not automatically ensure tables on startup: {e}")

    yield
    try:
        from app.services.email import _http_client
        if _http_client and not _http_client.is_closed:
            await _http_client.aclose()
    except Exception:
        pass
    log.info("Tempest Progress Tracker shutting down")


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="Tempest Progress Tracker API",
        description=(
            "Backend API for the Tempest Progress Tracker — "
            "Digital Attendance and Productivity Tracker for Students."
        ),
        version="0.1.0",
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url=f"{settings.API_V1_PREFIX}/docs",
        redoc_url=f"{settings.API_V1_PREFIX}/redoc",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^https?://([a-zA-Z0-9_-]+\.)?vercel\.app$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request-ID middleware ─────────────────────────────────────────────────
    class RequestIDMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            rid = request.headers.get("X-Request-ID") or new_request_id()
            token = request_id_var.set(rid)
            try:
                response = await call_next(request)
                response.headers["X-Request-ID"] = rid
                return response
            finally:
                request_id_var.reset(token)

    app.add_middleware(RequestIDMiddleware)

    # ── Request-size limit middleware ─────────────────────────────────────────
    class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > settings.MAX_REQUEST_SIZE_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "REQUEST_TOO_LARGE",
                            "message": f"Request body exceeds the {settings.MAX_REQUEST_SIZE_BYTES}-byte limit.",
                            "request_id": request_id_var.get(""),
                            "details": None,
                        }
                    },
                )
            return await call_next(request)

    app.add_middleware(RequestSizeLimitMiddleware)

    # ── Security-headers middleware ───────────────────────────────────────────
    class SecurityHeadersMiddleware(BaseHTTPMiddleware):
        """Add defensive HTTP security headers to every response."""

        async def dispatch(self, request: Request, call_next):
            response = await call_next(request)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("X-XSS-Protection", "0")  # modern browsers ignore; CSP preferred
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            response.headers.setdefault(
                "Permissions-Policy",
                "geolocation=(), microphone=(), camera=()",
            )
            # Strict-Transport-Security only on HTTPS (production)
            if settings.is_production:
                response.headers.setdefault(
                    "Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload"
                )
            return response

    app.add_middleware(SecurityHeadersMiddleware)

    # ── Exception handlers ────────────────────────────────────────────────────
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # ── Health & Ping ─────────────────────────────────────────────────────────
    @app.get("/health", summary="Top-level health check")
    async def root_health():
        return {"status": "ok", "app": "Tempest Progress Tracker", "env": settings.APP_ENV}

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(health.router)  # /health/live, /health/ready
    app.include_router(health.router, prefix=settings.API_V1_PREFIX)
    app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
    app.include_router(class_group.router, prefix=settings.API_V1_PREFIX)
    app.include_router(timetable.router, prefix=settings.API_V1_PREFIX)
    app.include_router(attendance.router, prefix=settings.API_V1_PREFIX)
    app.include_router(leave.router, prefix=settings.API_V1_PREFIX)
    app.include_router(exams.router, prefix=settings.API_V1_PREFIX)
    app.include_router(marks.router, prefix=settings.API_V1_PREFIX)
    app.include_router(assignments.router, prefix=settings.API_V1_PREFIX)
    app.include_router(todos.router, prefix=settings.API_V1_PREFIX)
    app.include_router(goals.router, prefix=settings.API_V1_PREFIX)
    app.include_router(timer.router, prefix=settings.API_V1_PREFIX)
    app.include_router(announcements.router, prefix=settings.API_V1_PREFIX)
    app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX)
    app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)
    app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
    app.include_router(notifications.jobs_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_app()

