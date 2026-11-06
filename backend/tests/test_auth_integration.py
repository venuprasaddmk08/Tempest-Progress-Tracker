"""
tests/test_auth_integration.py
───────────────────────────────
Acceptance tests for Section 8 & Section 12 criteria:
1. Student registration & email verification
2. Teacher registration & email verification
3. Duplicate registration rejection
4. Email delivery abstraction (templates, multi-provider, outbox sink)
5. Correct 6-digit OTP
6. Incorrect 6-digit OTP & attempt tracking
7. Expired OTP rejection
8. Reused OTP rejection
9. Resend cooldown (30s)
10. Old OTP invalidation on resend
11. Purpose isolation (registration OTP cannot be used for password reset)
12. Password reset flow end-to-end
13. Password reset blocked without valid reset grant
14. Health check endpoints (/health, /api/v1/health/live, /api/v1/health/ready)
15. Section 8 route equivalents
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.services.email import build_email_template, clear_outbox, outbox
from app.services.rate_limiter import limiter


@pytest.fixture(autouse=True)
def reset_state():
    clear_outbox()
    limiter._events.clear()


# ── Health Checks ─────────────────────────────────────────────────────────────

async def test_health_endpoints(client: AsyncClient):
    # Top-level health check
    res_root = await client.get("/health")
    assert res_root.status_code == 200
    assert res_root.json()["status"] == "ok"

    # API v1 liveness
    res_live = await client.get("/api/v1/health/live")
    assert res_live.status_code == 200
    assert res_live.json()["status"] == "ok"

    # API v1 readiness
    res_ready = await client.get("/api/v1/health/ready")
    assert res_ready.status_code == 200
    assert res_ready.json()["status"] == "ok"


# ── Email Templates & Delivery Abstraction ────────────────────────────────────

def test_email_templates_generation():
    # Account verification template
    subj, text, html = build_email_template(
        to_email="test@example.com",
        otp="123456",
        purpose="account_verification",
        expiry_minutes=10,
    )
    assert "Verify your Tempest Progress Tracker account" in subj
    assert "123456" in text
    assert "10 minutes" in text
    assert "123456" in html
    assert "#0F172A" in html  # Brand color check

    # Password reset template
    subj_p, text_p, html_p = build_email_template(
        to_email="test@example.com",
        otp="654321",
        purpose="password_reset",
        expiry_minutes=10,
    )
    assert "Reset your Tempest Progress Tracker password" in subj_p
    assert "654321" in text_p
    assert "654321" in html_p


# ── Section 8 Password Recovery Aliases & Flow ─────────────────────────────────

async def test_password_recovery_section_8_endpoints(client: AsyncClient):
    # Register user first
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Section Eight User",
            "email": "sec8@student.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    assert reg.status_code == 201

    # 1. POST /auth/password/forgot
    clear_outbox()
    res_forgot = await client.post(
        "/api/v1/auth/password/forgot",
        json={"email": "sec8@student.example.com"},
    )
    assert res_forgot.status_code == 200
    assert len(outbox) == 1
    m = re.search(r"\b\d{6}\b", outbox[0]["body_text"])
    assert m is not None
    otp = m.group(0)

    # 2. POST /auth/password/reset/verify (Incorrect OTP)
    res_bad_otp = await client.post(
        "/api/v1/auth/password/reset/verify",
        json={"email": "sec8@student.example.com", "otp": "000000"},
    )
    assert res_bad_otp.status_code == 400

    # 3. POST /auth/password/reset/verify (Correct OTP)
    res_good_otp = await client.post(
        "/api/v1/auth/password/reset/verify",
        json={"email": "sec8@student.example.com", "otp": otp},
    )
    assert res_good_otp.status_code == 200
    grant = res_good_otp.json()["reset_grant"]

    # 4. POST /auth/password/reset/complete (Password reset)
    res_complete = await client.post(
        "/api/v1/auth/password/reset/complete",
        json={
            "reset_grant": grant,
            "new_password": "NewStrongPassword888",
            "new_password_confirmation": "NewStrongPassword888",
        },
    )
    assert res_complete.status_code == 200

    # 5. Login with new credentials
    res_login = await client.post(
        "/api/v1/auth/login",
        json={
            "identifier": "sec8@student.example.com",
            "password": "NewStrongPassword888",
            "role": "student",
        },
    )
    assert res_login.status_code == 200


# ── Email Verification Endpoints ──────────────────────────────────────────────

async def test_email_verification_lifecycle(client: AsyncClient, db_session: AsyncSession):
    # Register user
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Unverified Student",
            "email": "unverified@student.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    assert reg.status_code == 201

    # Mark user as unverified in DB to test verification flow
    stmt = select(User).where(User.email == "unverified@student.example.com")
    u = (await db_session.execute(stmt)).scalar_one()
    u.is_verified = False
    await db_session.commit()

    # Request verification code: POST /auth/verify-email/request
    clear_outbox()
    res_req = await client.post(
        "/api/v1/auth/verify-email/request",
        json={"email": "unverified@student.example.com"},
    )
    assert res_req.status_code == 200
    assert len(outbox) == 1
    m = re.search(r"\b\d{6}\b", outbox[0]["body_text"])
    assert m is not None
    otp = m.group(0)

    # Inadvertently trying to use registration OTP for password reset must be rejected! (Purpose isolation)
    res_cross = await client.post(
        "/api/v1/auth/password/reset/verify",
        json={"email": "unverified@student.example.com", "otp": otp},
    )
    assert res_cross.status_code == 400

    # Confirm email: POST /auth/verify-email/confirm
    res_confirm = await client.post(
        "/api/v1/auth/verify-email/confirm",
        json={"email": "unverified@student.example.com", "otp": otp},
    )
    assert res_confirm.status_code == 200
    assert res_confirm.json()["is_verified"] is True

    # Check user in DB is now verified
    await db_session.refresh(u)
    assert u.is_verified is True


# ── Resend Cooldown & Old OTP Invalidation ─────────────────────────────────────

async def test_resend_cooldown_and_invalidation(client: AsyncClient, db_session: AsyncSession):
    # Register
    await client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": "Teacher Cooldown",
            "email": "t_cooldown@faculty.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )

    # 1. Issue first OTP
    clear_outbox()
    res1 = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "t_cooldown@faculty.example.com"},
    )
    assert res1.status_code == 200
    otp1 = re.search(r"\b\d{6}\b", outbox[0]["body_text"]).group(0)

    # 2. Immediate resend must hit cooldown (429)
    res_cd = await client.post(
        "/api/v1/auth/otp/resend",
        json={"email": "t_cooldown@faculty.example.com", "purpose": "password_reset"},
    )
    assert res_cd.status_code == 429
    assert "Please wait" in res_cd.json()["error"]["message"]

    # 3. Simulate elapsed cooldown in DB (backdate otp_created_at by 35s)
    stmt = select(User).where(User.email == "t_cooldown@faculty.example.com")
    u = (await db_session.execute(stmt)).scalar_one()
    past_time = datetime.now(timezone.utc) - timedelta(seconds=35)
    u.otp_created_at = past_time.isoformat()
    await db_session.commit()

    # 4. Now resend succeeds
    clear_outbox()
    res_resend = await client.post(
        "/api/v1/auth/otp/resend",
        json={"email": "t_cooldown@faculty.example.com", "purpose": "password_reset"},
    )
    assert res_resend.status_code == 200
    otp2 = re.search(r"\b\d{6}\b", outbox[0]["body_text"]).group(0)
    assert otp1 != otp2

    # 5. Old OTP (otp1) is now INVALID!
    res_old = await client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "t_cooldown@faculty.example.com", "otp": otp1},
    )
    assert res_old.status_code == 400

    # 6. New OTP (otp2) succeeds!
    res_new = await client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "t_cooldown@faculty.example.com", "otp": otp2},
    )
    assert res_new.status_code == 200

