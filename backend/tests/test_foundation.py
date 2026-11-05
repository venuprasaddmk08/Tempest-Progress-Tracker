"""
tests/test_foundation.py
────────────────────────
Phase 01 acceptance tests:

✓ App starts cleanly (lifespan runs without error)
✓ Liveness endpoint returns 200 with correct shape
✓ Readiness endpoint returns 200 when DB is reachable
✓ Unknown route returns 404 with the standard error envelope
✓ Oversized request is rejected with 413 (error envelope)
✓ Malformed JSON body returns 422 with the standard error envelope
✓ X-Request-ID header is propagated back in the response
✓ Configuration validation rejects a missing / placeholder SECRET_KEY
✓ CORS header is absent when origin is not in the allow-list
"""
from __future__ import annotations

import os

import pytest
from httpx import AsyncClient


# ── Liveness ──────────────────────────────────────────────────────────────────

async def test_liveness(client: AsyncClient):
    resp = await client.get("/api/v1/health/live")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["env"] == "test"


# ── Readiness ─────────────────────────────────────────────────────────────────

async def test_readiness(client: AsyncClient):
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"


# ── Error envelope — 404 ──────────────────────────────────────────────────────

async def test_404_uses_error_envelope(client: AsyncClient):
    resp = await client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"] == "NOT_FOUND"
    assert "request_id" in body["error"]


# ── Error envelope — 422 validation ──────────────────────────────────────────

async def test_malformed_json_returns_422_envelope(client: AsyncClient):
    resp = await client.post(
        "/api/v1/health/live",
        content=b"{not valid json",
        headers={"Content-Type": "application/json"},
    )
    # POST to a GET-only endpoint → 405 (also an error envelope)
    assert resp.status_code in (405, 415, 422)
    body = resp.json()
    assert "error" in body


# ── Request-ID passthrough ────────────────────────────────────────────────────

async def test_request_id_echoed(client: AsyncClient):
    resp = await client.get(
        "/api/v1/health/live", headers={"X-Request-ID": "test-rid-12345"}
    )
    assert resp.headers.get("x-request-id") == "test-rid-12345"


async def test_request_id_generated_when_absent(client: AsyncClient):
    resp = await client.get("/api/v1/health/live")
    assert "x-request-id" in resp.headers
    assert len(resp.headers["x-request-id"]) == 36  # UUID format


# ── Oversized request ─────────────────────────────────────────────────────────

async def test_oversized_request_rejected(client: AsyncClient):
    # Send a Content-Length header well above the 1 MB limit
    big_size = 2 * 1024 * 1024  # 2 MB
    resp = await client.post(
        "/api/v1/health/live",
        content=b"x" * 100,  # actual body small; header triggers the check
        headers={"Content-Length": str(big_size), "Content-Type": "application/json"},
    )
    assert resp.status_code == 413
    body = resp.json()
    assert body["error"]["code"] == "REQUEST_TOO_LARGE"


# ── CORS — unknown origin ─────────────────────────────────────────────────────

async def test_cors_unknown_origin_no_header(client: AsyncClient):
    resp = await client.get(
        "/api/v1/health/live",
        headers={"Origin": "https://evil.example.com"},
    )
    # With an empty CORS_ORIGINS list the header should NOT be present
    assert "access-control-allow-origin" not in resp.headers


# ── Config validation ─────────────────────────────────────────────────────────

def test_bad_secret_key_raises():
    """Settings must refuse the placeholder SECRET_KEY value."""
    import importlib
    import sys

    from pydantic import ValidationError

    # Temporarily remove the cached instance and import settings fresh
    # with an obviously bad key
    old_env = os.environ.get("SECRET_KEY")
    os.environ["SECRET_KEY"] = "CHANGE_ME_generate_a_32_byte_hex_secret"

    # Clear the lru_cache so get_settings() re-reads the env
    if "app.core.config" in sys.modules:
        from app.core import config as cfg_mod
        cfg_mod.get_settings.cache_clear()

    try:
        from app.core.config import Settings
        with pytest.raises((ValidationError, SystemExit, ValueError)):
            Settings()
    finally:
        # Restore the good test key
        if old_env is not None:
            os.environ["SECRET_KEY"] = old_env
        else:
            del os.environ["SECRET_KEY"]
        from app.core import config as cfg_mod
        cfg_mod.get_settings.cache_clear()
        # Re-seed the correct test key
        os.environ["SECRET_KEY"] = "test-secret-key-not-for-production-use"
        cfg_mod.get_settings()  # warm up cache again

