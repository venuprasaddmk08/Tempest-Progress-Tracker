"""
app/core/logging.py
───────────────────
Structured JSON logging with timestamps, severity, request_id, and
safe redaction of common secret field names.
"""
from __future__ import annotations

import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any, MutableMapping

request_id_var: ContextVar[str] = ContextVar("request_id", default="")

_REDACT_KEYS = frozenset(
    {
        "password",
        "new_password",
        "old_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "secret_key",
        "authorization",
        "cookie",
        "otp",
        "pin",
    }
)


def _redact(data: Any, depth: int = 0) -> Any:
    """Recursively redact sensitive keys from dicts."""
    if depth > 5:
        return data
    if isinstance(data, dict):
        return {
            k: "***REDACTED***" if k.lower() in _REDACT_KEYS else _redact(v, depth + 1)
            for k, v in data.items()
        }
    if isinstance(data, (list, tuple)):
        return [_redact(item, depth + 1) for item in data]
    return data


class _StructuredFormatter(logging.Formatter):
    """Emit log records as single-line JSON."""

    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        import json
        import datetime

        payload: MutableMapping[str, Any] = {
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "severity": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(""),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        # Attach extra fields (redacted)
        for key, value in record.__dict__.items():
            if key not in {
                "args",
                "asctime",
                "created",
                "exc_info",
                "exc_text",
                "filename",
                "funcName",
                "id",
                "levelname",
                "levelno",
                "lineno",
                "message",
                "module",
                "msecs",
                "msg",
                "name",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "stack_info",
                "thread",
                "threadName",
                "taskName",
            } and not key.startswith("_"):
                payload[key] = _redact(value)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Install structured logging on the root logger."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_StructuredFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


def new_request_id() -> str:
    return str(uuid.uuid4())

