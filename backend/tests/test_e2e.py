"""
tests/test_e2e.py
──────────────────
Phase-12 End-to-End acceptance tests for Tempest Progress Tracker.

Each test covers a complete user journey from registration through key workflows:
  1. Student journey: registration → invitation → enrollment → dashboard
  2. Teacher journey: registration → class → timetable → bulk attendance
  3. Leave workflow: request → decision → notification → history
  4. Academic journey: exam creation → marks → analytics visibility
  5. Account deletion: delete → cannot authenticate afterward
  6. Security headers: response contains expected defensive headers
  7. RBAC: student cannot access teacher-only endpoints
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from app.services.email import clear_outbox as clear_email_outbox
from app.services.rate_limiter import limiter


# ─────────────────────────────────────────────
# Reset stateful singletons between tests
# ─────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_services():
    clear_email_outbox()
    limiter._events.clear()


# ─────────────────────────────────────────────
# Shared auth helpers
# ─────────────────────────────────────────────

async def _register_teacher(client: AsyncClient, name: str, email: str, pw: str = "Password123") -> dict:
    reg = await client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": name,
            "email": email,
            "password": pw,
            "password_confirmation": pw,
            "department": "Computer Science",
        },
    )
    assert reg.status_code == 201, reg.json()
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": pw, "role": "teacher"},
    )
    assert login.status_code == 200, login.json()
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "refresh_token": tokens["refresh_token"],
        "public_id": tokens["public_id"],
        "email": email,
        "password": pw,
    }


async def _register_student(client: AsyncClient, name: str, email: str, pw: str = "Password123") -> dict:
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": name,
            "email": email,
            "password": pw,
            "password_confirmation": pw,
            "year_of_study": 2,
        },
    )
    assert reg.status_code == 201, reg.json()
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": pw, "role": "student"},
    )
    assert login.status_code == 200, login.json()
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "refresh_token": tokens["refresh_token"],
        "public_id": tokens["public_id"],
        "email": email,
        "password": pw,
    }


async def _create_class(client: AsyncClient, teacher: dict, name: str = "CS101") -> str:
    res = await client.post(
        "/api/v1/classes",
        headers=teacher["headers"],
        json={"name": name, "subject": "Computer Science", "academic_year": "2026-27"},
    )
    assert res.status_code == 201, res.json()
    return res.json()["id"]


async def _enroll_student(client: AsyncClient, teacher: dict, student: dict, class_id: str):
    inv = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=teacher["headers"],
        json={"identifier": student["email"]},
    )
    assert inv.status_code == 201, inv.json()
    inv_id = inv.json()["id"]
    acc = await client.post(
        f"/api/v1/classes/invitations/{inv_id}/accept",
        headers=student["headers"],
    )
    assert acc.status_code == 200, acc.json()


# ─────────────────────────────────────────────
# E2E 1 — Student registration → invitation → enrollment → dashboard
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_student_registration_to_dashboard(client: AsyncClient):
    """
    Full student journey:
    1. Teacher registers and creates a class
    2. Teacher invites the student by email
    3. Student registers and accepts the invitation
    4. Student retrieves dashboard — sees class-related metrics
    5. Teacher verifies the student appears in the class roster
    """
    teacher = await _register_teacher(client, "E2E Teacher", "e2e.teacher@tempest.example.com")
    student = await _register_student(client, "E2E Student", "e2e.student@tempest.example.com")

    class_id = await _create_class(client, teacher, "E2E Class 101")

    # Teacher invites the student
    inv_res = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=teacher["headers"],
        json={"identifier": student["email"]},
    )
    assert inv_res.status_code == 201, inv_res.json()
    inv_id = inv_res.json()["id"]

    # Student accepts the invitation
    accept_res = await client.post(
        f"/api/v1/classes/invitations/{inv_id}/accept",
        headers=student["headers"],
    )
    assert accept_res.status_code == 200, accept_res.json()
    assert accept_res.json()["roll_number"] is not None  # auto-assigned sequential roll

    # Student retrieves dashboard — should reflect student metrics
    dash_res = await client.get("/api/v1/dashboard/summary", headers=student["headers"])
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert "pending_todos_count" in dash
    assert dash["role"] == "student"

    # Teacher views roster — student should appear
    roster_res = await client.get(
        f"/api/v1/attendance/classes/{class_id}/roster",
        headers=teacher["headers"],
    )
    assert roster_res.status_code == 200
    roster_data = roster_res.json()
    student_ids = [s["student_id"] for s in roster_data["students"]]
    assert len(student_ids) == 1

    # Student profile endpoint
    profile_res = await client.get("/api/v1/auth/me", headers=student["headers"])
    assert profile_res.status_code == 200
    assert profile_res.json()["public_id"] == student["public_id"]


# ─────────────────────────────────────────────
# E2E 2 — Teacher registration → class creation → timetable → bulk attendance
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_teacher_class_timetable_attendance(client: AsyncClient):
    """
    Full teacher journey:
    1. Teacher registers, creates a class, enrolls 2 students
    2. Teacher creates a timetable slot for Monday period 1
    3. Teacher bulk-marks attendance (1 present, 1 absent)
    4. Student checks summary and verifies attendance tracking
    """
    teacher = await _register_teacher(client, "E2E Teacher2", "e2e.teacher2@tempest.example.com")
    s1 = await _register_student(client, "Student Alpha", "e2e.alpha@tempest.example.com")
    s2 = await _register_student(client, "Student Beta", "e2e.beta@tempest.example.com")

    class_id = await _create_class(client, teacher, "E2E Attendance Class")
    await _enroll_student(client, teacher, s1, class_id)
    await _enroll_student(client, teacher, s2, class_id)

    # Create timetable slot
    slot_res = await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=teacher["headers"],
        json={
            "day_of_week": "monday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "09:50",
            "subject": "Introduction to CS",
        },
    )
    assert slot_res.status_code == 201, slot_res.json()

    # Get the roster to find student profile IDs
    roster_res = await client.get(
        f"/api/v1/attendance/classes/{class_id}/roster",
        headers=teacher["headers"],
    )
    assert roster_res.status_code == 200
    roster_data = roster_res.json()
    assert roster_data["total_students"] == 2
    sid1 = roster_data["students"][0]["student_id"]
    sid2 = roster_data["students"][1]["student_id"]

    # Bulk mark: default_present=True, sid2 absent
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    mark_res = await client.post(
        "/api/v1/attendance/mark",
        headers=teacher["headers"],
        json={
            "class_group_id": class_id,
            "session_date": today_str,
            "period_number": 1,
            "default_present": True,
            "absent_student_ids": [sid2],
        },
    )
    assert mark_res.status_code == 201, mark_res.json()
    mark_data = mark_res.json()
    assert mark_data["present_count"] == 1
    assert mark_data["absent_count"] == 1

    # Student 1 checks attendance summary
    summary_res = await client.get("/api/v1/attendance/summary", headers=s1["headers"])
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["overall"]["conducted_classes"] >= 1


# ─────────────────────────────────────────────
# E2E 3 — Leave request → decision → notification
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_leave_request_decision_and_notification(client: AsyncClient):
    """
    Full leave workflow:
    1. Student submits a leave request
    2. Duplicate/overlapping leave is rejected
    3. Teacher approves
    4. Student receives a leave-category notification
    5. Student can view leave history via /leaves/mine
    """
    teacher = await _register_teacher(client, "E2E Teacher3", "e2e.teacher3@tempest.example.com")
    student = await _register_student(client, "E2E LeaveStudent", "e2e.leave@tempest.example.com")

    class_id = await _create_class(client, teacher, "E2E Leave Class")
    await _enroll_student(client, teacher, student, class_id)

    today = datetime.now(timezone.utc)
    start_str = (today + timedelta(days=2)).strftime("%Y-%m-%d")
    end_str = (today + timedelta(days=3)).strftime("%Y-%m-%d")

    # Student submits leave request
    lr_res = await client.post(
        "/api/v1/leaves",
        headers=student["headers"],
        json={
            "class_group_id": class_id,
            "start_date": start_str,
            "end_date": end_str,
            "reason": "Medical appointment for routine check-up",
        },
    )
    assert lr_res.status_code == 201, lr_res.json()
    lr_id = lr_res.json()["id"]
    assert lr_res.json()["status"] == "pending"

    # Duplicate request for same dates → rejected with 400 or 409
    dup_res = await client.post(
        "/api/v1/leaves",
        headers=student["headers"],
        json={
            "class_group_id": class_id,
            "start_date": start_str,
            "end_date": end_str,
            "reason": "Trying to submit again",
        },
    )
    assert dup_res.status_code in (400, 409)

    # Teacher approves
    approve_res = await client.post(
        f"/api/v1/leaves/{lr_id}/decision",
        headers=teacher["headers"],
        json={"decision": "approved"},
    )
    assert approve_res.status_code == 200, approve_res.json()
    assert approve_res.json()["status"] == "approved"

    # Student checks leave history
    history_res = await client.get("/api/v1/leaves/mine", headers=student["headers"])
    assert history_res.status_code == 200
    leave_entries = history_res.json()
    approved = [lr for lr in leave_entries if lr["id"] == lr_id]
    assert len(approved) == 1
    assert approved[0]["status"] == "approved"

    # Student should have received a leave notification
    notif_res = await client.get(
        "/api/v1/notifications?category=leave",
        headers=student["headers"],
    )
    assert notif_res.status_code == 200
    leave_notifs = notif_res.json()
    assert len(leave_notifs) >= 1


# ─────────────────────────────────────────────
# E2E 4 — Exam creation → marks → analytics visibility
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_exam_marks_and_analytics(client: AsyncClient):
    """
    Full academic journey:
    1. Teacher creates and publishes an exam
    2. Teacher enters marks for a student as draft
    3. Student cannot see unpublished draft marks
    4. Teacher publishes the marks
    5. Student can see published marks and history analytics
    """
    teacher = await _register_teacher(client, "E2E AcadTeacher", "e2e.acad.teacher@tempest.example.com")
    s1 = await _register_student(client, "E2E AcadStudent1", "e2e.acad.s1@tempest.example.com")

    class_id = await _create_class(client, teacher, "E2E Academic Class")
    await _enroll_student(client, teacher, s1, class_id)

    exam_date_str = (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d")

    # Create exam
    exam_res = await client.post(
        "/api/v1/exams",
        headers=teacher["headers"],
        json={
            "name": "E2E Midterm Exam",
            "class_group_id": class_id,
            "exam_date": exam_date_str,
            "start_time": "10:00",
            "end_time": "12:00",
            "max_marks": 100.0,
        },
    )
    assert exam_res.status_code == 201, exam_res.json()
    exam_id = exam_res.json()["id"]

    # Publish exam
    pub_res = await client.post(
        f"/api/v1/exams/{exam_id}/publish",
        headers=teacher["headers"],
    )
    assert pub_res.status_code == 200

    # Roster to get student_id
    roster_res = await client.get(
        f"/api/v1/attendance/classes/{class_id}/roster",
        headers=teacher["headers"],
    )
    roster_data = roster_res.json()
    student_id = roster_data["students"][0]["student_id"]

    # Teacher enters marks (draft state: publish_now=False)
    marks_res = await client.post(
        f"/api/v1/exams/{exam_id}/marks",
        headers=teacher["headers"],
        json={
            "marks": [{"student_id": student_id, "marks_obtained": 85.0}],
            "publish_now": False,
        },
    )
    assert marks_res.status_code == 200, marks_res.json()

    # Student CANNOT see unpublished draft marks
    s1_draft_res = await client.get(
        f"/api/v1/exams/{exam_id}/marks",
        headers=s1["headers"],
    )
    assert s1_draft_res.status_code in (403, 404) or len(s1_draft_res.json()) == 0

    # Teacher publishes marks
    pub_marks_res = await client.post(
        f"/api/v1/exams/{exam_id}/marks/publish",
        headers=teacher["headers"],
    )
    assert pub_marks_res.status_code == 200

    # Student can now see their own published marks
    s1_marks_res = await client.get(
        f"/api/v1/exams/{exam_id}/marks",
        headers=s1["headers"],
    )
    assert s1_marks_res.status_code == 200
    marks_list = s1_marks_res.json()
    assert len(marks_list) >= 1
    assert float(marks_list[0]["marks_obtained"]) == 85.0

    # Performance trends history endpoint
    analytics_res = await client.get(
        "/api/v1/marks/history",
        headers=s1["headers"],
    )
    assert analytics_res.status_code == 200
    history_data = analytics_res.json()
    assert "assessments" in history_data or "subjects" in history_data


# ─────────────────────────────────────────────
# E2E 5 — Account deletion → cannot authenticate
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_account_deletion_blocks_authentication(client: AsyncClient):
    """
    Account deletion E2E:
    1. Student registers and logs in successfully
    2. Student deletes their own account with password
    3. Subsequent login attempt is rejected (401)
    4. Profile request with old token is rejected
    """
    student = await _register_student(client, "E2E DeleteMe", "e2e.deleteme@tempest.example.com")

    # Delete account via DELETE /api/v1/auth/me
    del_res = await client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=student["headers"],
        json={"password": student["password"]},
    )
    assert del_res.status_code == 200

    # Login should now fail with 401
    post_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": student["email"], "password": student["password"], "role": "student"},
    )
    assert post_login.status_code == 401

    # Profile endpoint should fail (token revoked / user gone)
    profile_res = await client.get("/api/v1/auth/me", headers=student["headers"])
    assert profile_res.status_code == 401


# ─────────────────────────────────────────────
# E2E 6 — Security headers on all responses
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_security_headers_present(client: AsyncClient):
    """
    Verify defensive HTTP security headers are present on API responses.
    """
    res = await client.get("/api/v1/health/live")
    assert res.status_code == 200

    # Required defensive headers
    assert res.headers.get("x-content-type-options") == "nosniff", (
        "X-Content-Type-Options: nosniff must be set"
    )
    assert res.headers.get("x-frame-options") == "DENY", (
        "X-Frame-Options: DENY must be set"
    )
    assert "referrer-policy" in res.headers, "Referrer-Policy must be set"
    assert "permissions-policy" in res.headers, "Permissions-Policy must be set"

    # X-Request-ID must be echoed (even when not supplied)
    assert "x-request-id" in res.headers, "X-Request-ID must be present"


# ─────────────────────────────────────────────
# E2E 7 — RBAC: student cannot access teacher-only endpoints
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_rbac_student_cannot_act_as_teacher(client: AsyncClient):
    """
    Role-based access control: a student's token must be rejected
    on teacher-only endpoints.
    """
    student = await _register_student(client, "RBAC Student", "rbac.student@tempest.example.com")
    teacher = await _register_teacher(client, "RBAC Teacher", "rbac.teacher@tempest.example.com")

    class_id = await _create_class(client, teacher, "RBAC Class")

    # Student attempts to create a class (teacher-only)
    s_create_res = await client.post(
        "/api/v1/classes",
        headers=student["headers"],
        json={"name": "Hack", "subject": "Hacking", "academic_year": "2026-27"},
    )
    assert s_create_res.status_code == 403

    # Student cannot view outbox (teacher-only)
    outbox_res = await client.get(
        "/api/v1/notifications/outbox",
        headers=student["headers"],
    )
    assert outbox_res.status_code == 403

    # Unauthenticated request → 401
    unauth_res = await client.get("/api/v1/notifications")
    assert unauth_res.status_code == 401
