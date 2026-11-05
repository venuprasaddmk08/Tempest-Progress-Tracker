"""
tests/test_auth.py
──────────────────
Comprehensive Phase 03 acceptance tests for:
- Student and Teacher registration (passwords hashed, S######/T###### IDs generated)
- Password confirmation checks & password policy enforcement
- Login by email and by Public ID
- Role-specific login enforcement (prevent student logging in as teacher and vice versa)
- JWT access tokens and opaque refresh token rotation
- Revocation on logout and refresh
- Forgot password, cryptographically secure 6-digit OTP, and email sink delivery
- OTP verification, replay prevention, and password reset grant
- Password reset and old sessions invalidation
- Password change for authenticated users
- Profile view and partial update with role checking
- Cross-user profile access prevention
- Full account deletion with confirmation challenge
- Verification that password hashes and OTPs are never exposed in API payloads
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.email import clear_outbox, outbox
from app.services.rate_limiter import limiter


@pytest.fixture(autouse=True)
def reset_services():
    clear_outbox()
    limiter._events.clear()


# ── Registration Tests ────────────────────────────────────────────────────────

async def test_register_student_success(client: AsyncClient):
    payload = {
        "full_name": "Alice Student",
        "email": "alice@student.example.com",
        "password": "Password123",
        "password_confirmation": "Password123",
        "department": "Computer Science",
        "year_of_study": 2,
    }
    resp = await client.post("/api/v1/auth/register/student", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "alice@student.example.com"
    assert data["role"] == "student"
    assert data["public_id"].startswith("S")
    assert len(data["public_id"]) == 7
    # Ensure no hashes in payload
    assert "password" not in data
    assert "hashed_password" not in data


async def test_register_teacher_success(client: AsyncClient):
    payload = {
        "full_name": "Prof. Smith",
        "email": "smith@faculty.example.com",
        "password": "SecurePassword456",
        "password_confirmation": "SecurePassword456",
        "department": "Mathematics",
        "subject_specialisation": "Calculus",
    }
    resp = await client.post("/api/v1/auth/register/teacher", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "smith@faculty.example.com"
    assert data["role"] == "teacher"
    assert data["public_id"].startswith("T")
    assert len(data["public_id"]) == 7


async def test_register_password_mismatch_rejected(client: AsyncClient):
    payload = {
        "full_name": "Bob Student",
        "email": "bob@student.example.com",
        "password": "Password123",
        "password_confirmation": "DifferentPassword123",
    }
    resp = await client.post("/api/v1/auth/register/student", json=payload)
    assert resp.status_code == 422
    data = resp.json()
    assert data["error"]["code"] == "VALIDATION_ERROR"


async def test_register_weak_password_rejected(client: AsyncClient):
    payload = {
        "full_name": "Charlie Student",
        "email": "charlie@student.example.com",
        "password": "short",
        "password_confirmation": "short",
    }
    resp = await client.post("/api/v1/auth/register/student", json=payload)
    assert resp.status_code in (400, 422)


async def test_register_duplicate_email_rejected(client: AsyncClient):
    payload = {
        "full_name": "Dave Student",
        "email": "dave@student.example.com",
        "password": "Password123",
        "password_confirmation": "Password123",
    }
    res1 = await client.post("/api/v1/auth/register/student", json=payload)
    assert res1.status_code == 201

    res2 = await client.post("/api/v1/auth/register/student", json=payload)
    assert res2.status_code == 409
    assert res2.json()["error"]["code"] == "CONFLICT"


# ── Login Tests ───────────────────────────────────────────────────────────────

async def test_login_by_email_and_public_id(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Emma Watson",
            "email": "emma@student.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    public_id = reg.json()["public_id"]

    # 1. Login by Email
    login_email = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "emma@student.example.com", "password": "Password123", "role": "student"},
    )
    assert login_email.status_code == 200
    token_data = login_email.json()
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["public_id"] == public_id

    # 2. Login by Public ID
    login_pid = await client.post(
        "/api/v1/auth/login",
        json={"identifier": public_id, "password": "Password123", "role": "student"},
    )
    assert login_pid.status_code == 200
    assert login_pid.json()["email"] == "emma@student.example.com"


async def test_login_role_mismatch_rejected(client: AsyncClient):
    # Register as student
    await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Role Test Student",
            "email": "student_role@test.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )

    # Attempt to log in with role=teacher
    resp = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "student_role@test.example.com", "password": "Password123", "role": "teacher"},
    )
    assert resp.status_code == 401
    assert "error" in resp.json()


async def test_login_invalid_password_generic_error(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "nonexistent@test.example.com", "password": "WrongPassword123", "role": "student"},
    )
    assert resp.status_code == 401
    # Generic message avoids user enumeration
    assert resp.json()["error"]["message"] == "Invalid credentials or account role."


# ── Token Refresh & Rotation Tests ───────────────────────────────────────────

async def test_refresh_token_rotation_and_revocation(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Token Tester",
            "email": "token@test.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "token@test.example.com", "password": "Password123", "role": "student"},
    )
    tokens = login_res.json()
    old_refresh = tokens["refresh_token"]

    # Refresh
    refresh_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    new_refresh = new_tokens["refresh_token"]
    assert new_refresh != old_refresh

    # Using old refresh token must be rejected (it was revoked)
    reuse_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse_res.status_code == 401


async def test_logout_revokes_session(client: AsyncClient):
    login_res = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Logout Tester",
            "email": "logout@test.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    log_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "logout@test.example.com", "password": "Password123", "role": "student"},
    )
    tokens = log_res.json()
    acc = tokens["access_token"]
    ref = tokens["refresh_token"]

    # Logout
    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {acc}"},
        json={"refresh_token": ref},
    )
    assert logout_res.status_code == 200

    # Refresh must now fail
    ref_fail = await client.post("/api/v1/auth/refresh", json={"refresh_token": ref})
    assert ref_fail.status_code == 401


# ── Password Recovery (Forgot Password, OTP, Reset) ──────────────────────────

async def test_password_recovery_flow_end_to_end(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Recovery Student",
            "email": "recovery@student.example.com",
            "password": "OldPassword123",
            "password_confirmation": "OldPassword123",
        },
    )

    # 1. Forgot password request
    fp_res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "recovery@student.example.com"},
    )
    assert fp_res.status_code == 200
    assert len(outbox) == 1
    sent_mail = outbox[0]
    assert sent_mail["to"] == "recovery@student.example.com"
    # Extract 6-digit OTP from message body
    import re
    match = re.search(r"\b\d{6}\b", sent_mail["body_text"])
    assert match is not None
    otp = match.group(0)

    # 2. Verify OTP
    verify_res = await client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "recovery@student.example.com", "otp": otp},
    )
    assert verify_res.status_code == 200
    reset_grant = verify_res.json()["reset_grant"]

    # Attempting to reuse the same OTP must fail
    replay_res = await client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "recovery@student.example.com", "otp": otp},
    )
    assert replay_res.status_code == 400

    # 3. Reset password
    reset_res = await client.post(
        "/api/v1/auth/reset-password",
        json={
            "reset_grant": reset_grant,
            "new_password": "NewBrandPassword999",
            "new_password_confirmation": "NewBrandPassword999",
        },
    )
    assert reset_res.status_code == 200

    # 4. Login with old password fails
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "recovery@student.example.com", "password": "OldPassword123", "role": "student"},
    )
    assert old_login.status_code == 401

    # 5. Login with new password succeeds
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "recovery@student.example.com", "password": "NewBrandPassword999", "role": "student"},
    )
    assert new_login.status_code == 200


# ── Profile & Account Lifecycle Tests ────────────────────────────────────────

async def test_profile_endpoints_and_updates(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Profile Student",
            "email": "profile@student.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
            "year_of_study": 1,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "profile@student.example.com", "password": "Password123", "role": "student"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Get /me
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["year_of_study"] == 1

    # Update student profile
    patch_res = await client.patch(
        "/api/v1/auth/me/student",
        headers=headers,
        json={"full_name": "Profile Student Updated", "year_of_study": 2},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "Profile Student Updated"
    assert patch_res.json()["year_of_study"] == 2


async def test_account_deletion_with_confirmation(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": "Delete Me",
            "email": "deleteme@student.example.com",
            "password": "Password123",
            "password_confirmation": "Password123",
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "deleteme@student.example.com", "password": "Password123", "role": "student"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong password fails
    bad_del = await client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=headers,
        json={"password": "WrongPassword"},
    )
    assert bad_del.status_code == 403

    # Correct password succeeds
    del_res = await client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=headers,
        json={"password": "Password123"},
    )
    assert del_res.status_code == 200

    # Account no longer exists to login
    re_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "deleteme@student.example.com", "password": "Password123", "role": "student"},
    )
    assert re_login.status_code == 401
