"""
tests/test_leave.py
───────────────────
Phase 07 acceptance tests for student leave requests, decision deadlines,
2-hour review window, 24-hour max lifecycle, idempotent sweep background jobs,
post-leave absence checks, and immutable audit history.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient

from app.services.email import clear_outbox
from app.services.rate_limiter import limiter


@pytest.fixture(autouse=True)
def reset_services():
    clear_outbox()
    limiter._events.clear()


async def _auth_teacher(client: AsyncClient, name: str, email: str) -> dict:
    reg = await client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "password_confirmation": "Password123",
            "department": "Engineering",
        },
    )
    assert reg.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Password123", "role": "teacher"},
    )
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "public_id": tokens["public_id"],
        "email": email,
        "name": name,
    }


async def _auth_student(client: AsyncClient, name: str, email: str) -> dict:
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "password_confirmation": "Password123",
            "year_of_study": 2,
        },
    )
    assert reg.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Password123", "role": "student"},
    )
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "public_id": tokens["public_id"],
        "email": email,
        "name": name,
    }


async def _enroll_student(client: AsyncClient, teacher: dict, student: dict, class_id: str):
    inv = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=teacher["headers"],
        json={"identifier": student["email"]},
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]
    acc = await client.post(
        f"/api/v1/classes/invitations/{inv_id}/accept",
        headers=student["headers"],
    )
    assert acc.status_code == 200


# ── Leave Request Creation & Validation ──────────────────────────────────────

async def test_leave_request_creation_and_validation(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Leave", "prof.leave@college.example.com")
    s = await _auth_student(client, "Student One", "student.one@student.example.com")
    s_other = await _auth_student(client, "Student Other", "student.other@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Software Engineering", "subject": "CS401"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # 1. Non-member student cannot submit leave -> 403
    non_member_res = await client.post(
        "/api/v1/leaves",
        headers=s_other["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-11-20",
            "end_date": "2026-11-22",
            "reason": "Family emergency",
        },
    )
    assert non_member_res.status_code == 403

    # 2. End date earlier than start date rejected -> 422
    invalid_date_res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-11-22",
            "end_date": "2026-11-20",
            "reason": "Family emergency",
        },
    )
    assert invalid_date_res.status_code == 422

    # 3. Valid leave request creation
    valid_res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-11-20",
            "end_date": "2026-11-22",
            "reason": "Attending national robotics tournament",
        },
    )
    assert valid_res.status_code == 201
    leave = valid_res.json()
    assert leave["status"] == "pending"
    assert leave["class_name"] == "Software Engineering"
    assert leave["student_name"] == "Student One"

    # Verify authoritative countdown deadline timestamps
    def _parse_dt(s: str) -> datetime:
        """Parse ISO datetime, ensuring it is timezone-aware (UTC)."""
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    created_dt = _parse_dt(leave["created_at"])
    teacher_deadline_dt = _parse_dt(leave["teacher_response_deadline"])
    review_window_dt = _parse_dt(leave["review_window_ends_at"])
    expiry_dt = _parse_dt(leave["expires_at"])

    # 10 hours response deadline
    assert abs((teacher_deadline_dt - created_dt).total_seconds() - 36000) < 60
    # 12 hours review window (10h + 2h)
    assert abs((review_window_dt - created_dt).total_seconds() - 43200) < 60
    # 24 hours max lifecycle
    assert abs((expiry_dt - created_dt).total_seconds() - 86400) < 60


# ── Overlapping Request Prevention ───────────────────────────────────────────

async def test_overlapping_leave_request_rejected(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Overlap", "prof.overlap@college.example.com")
    s = await _auth_student(client, "Student Two", "student.two@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Networks", "subject": "CS302"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # First leave: Nov 15 to Nov 18
    res1 = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-11-15",
            "end_date": "2026-11-18",
            "reason": "Medical appointment and recovery",
        },
    )
    assert res1.status_code == 201

    # Overlapping leave: Nov 17 to Nov 20 -> 409 Conflict
    res2 = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-11-17",
            "end_date": "2026-11-20",
            "reason": "Another conflicting reason",
        },
    )
    assert res2.status_code == 409


# ── Student Leave Cancellation ───────────────────────────────────────────────

async def test_student_cancellation(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Cancel", "prof.cancel@college.example.com")
    s = await _auth_student(client, "Student Three", "student.three@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Operating Systems", "subject": "CS402"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-12-01",
            "end_date": "2026-12-02",
            "reason": "Personal travel",
        },
    )
    leave_id = res.json()["id"]

    # Student cancels while pending
    cancel_res = await client.post(f"/api/v1/leaves/{leave_id}/cancel", headers=s["headers"])
    assert cancel_res.status_code == 200
    cancelled_leave = cancel_res.json()
    assert cancelled_leave["status"] == "cancelled"

    # Audit trail contains "cancelled"
    audit_statuses = [a["to_status"] for a in cancelled_leave["audit_history"]]
    assert "cancelled" in audit_statuses

    # Cannot cancel again
    second_cancel = await client.post(f"/api/v1/leaves/{leave_id}/cancel", headers=s["headers"])
    assert second_cancel.status_code == 400


# ── Teacher Approval & Rejection Decisions ───────────────────────────────────

async def test_teacher_decisions_and_permissions(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Decision", "prof.decision@college.example.com")
    t_other = await _auth_teacher(client, "Prof Unauth", "prof.unauth@college.example.com")
    s = await _auth_student(client, "Student Four", "student.four@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Compiler Design", "subject": "CS501"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # 1. Leave 1: Approved by teacher
    leave1 = (await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-12-05",
            "end_date": "2026-12-06",
            "reason": "Representing college at hackathon",
        },
    )).json()

    # Unauthorized teacher cannot decide -> 403
    unauth_dec = await client.post(
        f"/api/v1/leaves/{leave1['id']}/decision",
        headers=t_other["headers"],
        json={"decision": "approved", "reason": "Looks good"},
    )
    assert unauth_dec.status_code == 403

    # Authorized teacher approves
    appr_res = await client.post(
        f"/api/v1/leaves/{leave1['id']}/decision",
        headers=t["headers"],
        json={"decision": "approved", "reason": "Approved, please catch up on lab work"},
    )
    assert appr_res.status_code == 200
    appr_data = appr_res.json()
    assert appr_data["status"] == "approved"
    assert appr_data["decided_by_name"] == "Prof Decision"
    assert appr_data["decision_reason"] == "Approved, please catch up on lab work"

    # 2. Leave 2: Rejection requires mandatory reason
    leave2 = (await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-12-10",
            "end_date": "2026-12-11",
            "reason": "Attending concert",
        },
    )).json()

    # Rejection without reason -> 422
    empty_rej = await client.post(
        f"/api/v1/leaves/{leave2['id']}/decision",
        headers=t["headers"],
        json={"decision": "rejected", "reason": "   "},
    )
    assert empty_rej.status_code == 422

    # Rejection with reason -> 200
    valid_rej = await client.post(
        f"/api/v1/leaves/{leave2['id']}/decision",
        headers=t["headers"],
        json={"decision": "rejected", "reason": "Concert is not an excused absence"},
    )
    assert valid_rej.status_code == 200
    rej_data = valid_rej.json()
    assert rej_data["status"] == "rejected"
    assert rej_data["decision_reason"] == "Concert is not an excused absence"


# ── 10-Hour Response Sweep & 2-Hour Review Window ────────────────────────────

async def test_ten_hour_and_two_hour_review_lifecycle(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Sweep", "prof.sweep@college.example.com")
    s = await _auth_student(client, "Student Five", "student.five@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "AI Systems", "subject": "CS602"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    leave_res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-12-15",
            "end_date": "2026-12-16",
            "reason": "Illness recovery",
        },
    )
    leave_id = leave_res.json()["id"]

    # 1. Sweep immediately: request is fresh, stays pending
    sweep1 = await client.post("/api/v1/leaves/sweep", headers=t["headers"])
    assert sweep1.status_code == 200
    l_fresh = (await client.get("/api/v1/leaves/mine", headers=s["headers"])).json()[0]
    assert l_fresh["status"] == "pending"

    # 2. Simulate 10.5 hours later via HTTP sweep with as_of param (uses test DB session)
    future_time_10h = datetime.now(timezone.utc) + timedelta(hours=10, minutes=30)
    as_of_str = future_time_10h.strftime("%Y-%m-%dT%H:%M:%SZ")
    sweep2 = await client.post(f"/api/v1/leaves/sweep?as_of={as_of_str}", headers=t["headers"])
    assert sweep2.status_code == 200
    stats = sweep2.json()
    assert stats["to_auto_rejected_review"] >= 1

    # Verify status changed to auto_rejected_review
    l_review = (await client.get("/api/v1/leaves/mine", headers=s["headers"])).json()[0]
    assert l_review["status"] == "auto_rejected_review"

    # 3. During review window, teacher CAN approve!
    appr_res = await client.post(
        f"/api/v1/leaves/{leave_id}/decision",
        headers=t["headers"],
        json={"decision": "approved", "reason": "Late approval granted during review window"},
    )
    assert appr_res.status_code == 200
    assert appr_res.json()["status"] == "approved"


async def test_review_window_elapsed_permanent_rejection(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Final", "prof.final@college.example.com")
    s = await _auth_student(client, "Student Six", "student.six@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Cloud Computing", "subject": "CS701"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    leave_res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "start_date": "2026-12-20",
            "end_date": "2026-12-21",
            "reason": "Family event",
        },
    )
    leave_id = leave_res.json()["id"]

    # Simulate 13 hours later via HTTP sweep with as_of param (uses test DB session)
    future_time_13h = datetime.now(timezone.utc) + timedelta(hours=13)
    as_of_str = future_time_13h.strftime("%Y-%m-%dT%H:%M:%SZ")
    sweep13 = await client.post(f"/api/v1/leaves/sweep?as_of={as_of_str}", headers=t["headers"])
    assert sweep13.status_code == 200
    stats = sweep13.json()
    assert stats["to_rejected"] >= 1

    # Verify status is permanently rejected
    l_final = (await client.get("/api/v1/leaves/mine", headers=s["headers"])).json()[0]
    assert l_final["status"] == "rejected"

    # Teacher CANNOT approve after permanent rejection
    late_appr = await client.post(
        f"/api/v1/leaves/{leave_id}/decision",
        headers=t["headers"],
        json={"decision": "approved", "reason": "Too late"},
    )
    assert late_appr.status_code == 400


# ── Teacher Leave Board Filtering ────────────────────────────────────────────

async def test_teacher_leave_board_filtering(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Board", "prof.board@college.example.com")
    s = await _auth_student(client, "Student Seven", "student.seven@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Big Data", "subject": "CS801"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # Create one approved and one pending leave
    l1 = (await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={"class_group_id": c, "start_date": "2026-12-01", "end_date": "2026-12-02", "reason": "Medical"},
    )).json()["id"]
    await client.post(f"/api/v1/leaves/{l1}/decision", headers=t["headers"], json={"decision": "approved"})

    await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={"class_group_id": c, "start_date": "2026-12-10", "end_date": "2026-12-12", "reason": "Symposium"},
    )

    # 1. Full board
    b_all = await client.get("/api/v1/leaves/board", headers=t["headers"])
    assert b_all.status_code == 200
    assert len(b_all.json()) == 2

    # 2. Filter approved
    b_appr = await client.get("/api/v1/leaves/board?status=approved", headers=t["headers"])
    assert b_appr.status_code == 200
    assert len(b_appr.json()) == 1
    assert b_appr.json()[0]["status"] == "approved"

    # 3. Filter pending
    b_pend = await client.get("/api/v1/leaves/board?status=pending", headers=t["headers"])
    assert b_pend.status_code == 200
    assert len(b_pend.json()) == 1
    assert b_pend.json()[0]["status"] == "pending"


# ── Post-Leave Attendance Check ──────────────────────────────────────────────

async def test_post_leave_attendance_alert(client: AsyncClient):
    t = await _auth_teacher(client, "Prof PostLeave", "prof.postleave@college.example.com")
    s = await _auth_student(client, "Student Eight", "student.eight@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Microservices", "subject": "CS901"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    # Student requests leave for Nov 01 to Nov 03, teacher approves
    leave_res = await client.post(
        "/api/v1/leaves",
        headers=s["headers"],
        json={"class_group_id": c, "start_date": "2026-11-01", "end_date": "2026-11-03", "reason": "Medical leave"},
    )
    leave_id = leave_res.json()["id"]
    await client.post(f"/api/v1/leaves/{leave_id}/decision", headers=t["headers"], json={"decision": "approved"})

    # Attendance taken during leave: Nov 02 (excused)
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c, "session_date": "2026-11-02", "period_number": 1, "default_present": True},
    )

    # Attendance taken AFTER leave: Nov 04 (marked absent)
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "session_date": "2026-11-04",
            "period_number": 1,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )

    # Run post-leave check
    chk_res = await client.post(f"/api/v1/leaves/{leave_id}/check-attendance", headers=t["headers"])
    assert chk_res.status_code == 200
    chk = chk_res.json()
    assert chk["alert_triggered"] is True
    assert chk["unexcused_absences_count"] >= 1
    assert "Student was marked absent on 2026-11-04 after returning from approved leave" in chk["message"]

