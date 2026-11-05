"""
app/core/errors.py
──────────────────
Consistent JSON error envelope used across all API responses.

Error shape:
{
    "error": {
        "code":       "SNAKE_CASE_ERROR_CODE",
        "message":    "Human-readable description.",
        "request_id": "uuid",
        "details":    null | [{"field": "...", "message": "..."}]
    }
}

Validation errors (422) add per-field details from Pydantic.
"""
from __future__ import annotations

from typing import Any, List, Optional

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_var


# ── Response models ──────────────────────────────────────────────────────────

class FieldError(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: Optional[List[FieldError]] = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


# ── Helpers ──────────────────────────────────────────────────────────────────

def _envelope(
    code: str,
    message: str,
    details: Optional[List[FieldError]] = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id_var.get(""),
            "details": [d.model_dump() for d in details] if details else None,
        }
    }


# ── Exception handlers ───────────────────────────────────────────────────────

async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        410: "GONE",
        422: "UNPROCESSABLE_ENTITY",
        429: "RATE_LIMITED",
        500: "INTERNAL_SERVER_ERROR",
    }.get(exc.status_code, "HTTP_ERROR")
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(code, str(exc.detail)),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = []
    for err in exc.errors():
        loc = " → ".join(str(p) for p in err["loc"] if p != "body")
        details.append(FieldError(field=loc or "body", message=err["msg"]))
    return JSONResponse(
        status_code=422,
        content=_envelope(
            "VALIDATION_ERROR",
            "One or more fields failed validation.",
            details,
        ),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    import logging
    logging.getLogger("tempest").exception("Unhandled exception", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content=_envelope("INTERNAL_SERVER_ERROR", "An unexpected error occurred."),
    )

