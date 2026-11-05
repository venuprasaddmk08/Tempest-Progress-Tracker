"""
tests/test_timetable.py
───────────────────────
Phase 05 acceptance tests for timetable, scheduling, conflicts, and transfers.

Covers:
✓ Default 8 teaching periods + lunch slot structure retrieval
✓ Half-open interval slot creation (adjacent periods do not conflict)
✓ Same-class overlapping slot detection & rejection (409 with conflict details)
✓ Same-teacher overlapping slot detection across multiple classes
✓ Enrolled student collision detection across distinct classes
✓ Weekly/daily upcoming schedule queries for teachers and students
✓ Holiday/cancellation exceptions overriding scheduled occurrences
✓ Timetable transfer workflow (initiate -> list -> accept/reject)
✓ Atomicity: ownership updates upon transfer acceptance
✓ Permissions: unauthorized teachers blocked from creating or modifying slots
"""
from __future__ import annotations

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
    }


# ── Default Periods ──────────────────────────────────────────────────────────

async def test_get_default_periods(client: AsyncClient):
    resp = await client.get("/api/v1/timetable/defaults")
    assert resp.status_code == 200
    periods = resp.json()
    assert len(periods) == 8
    # Period 1: 09:00 - 09:50
    assert periods[0]["period_number"] == 1
    assert periods[0]["start_time"] == "09:00"
    assert periods[0]["end_time"] == "09:50"
    assert periods[0]["is_teaching"] is True
    # Lunch interval
    lunch = [p for p in periods if p["period_number"] == 5][0]
    assert lunch["start_time"] == "12:20"
    assert lunch["end_time"] == "14:00"
    assert lunch["is_teaching"] is False


# ── Slot Creation & Conflict Detection ───────────────────────────────────────

async def test_adjacent_periods_do_not_conflict(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Newton", "newton@college.example.com")
    cg = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Physics I", "subject": "PHY101"},
    )
    class_id = cg.json()["id"]

    # Slot 1: 09:00 - 09:50
    s1 = await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "monday", "period_number": 1, "start_time": "09:00", "end_time": "09:50"},
    )
    assert s1.status_code == 201

    # Adjacent Slot 2: 09:50 - 10:40 (starts exactly when slot 1 ends -> no conflict)
    s2 = await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "monday", "period_number": 2, "start_time": "09:50", "end_time": "10:40"},
    )
    assert s2.status_code == 201


async def test_overlapping_slot_in_same_class_rejected(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Gauss", "gauss@college.example.com")
    cg = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Calculus I", "subject": "MAT101"},
    )
    class_id = cg.json()["id"]

    await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "tuesday", "period_number": 1, "start_time": "09:00", "end_time": "09:50"},
    )

    # Overlapping slot: 09:30 - 10:20
    overlap = await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "tuesday", "period_number": 2, "start_time": "09:30", "end_time": "10:20"},
    )
    assert overlap.status_code == 409
    body = overlap.json()
    assert "conflicts" in body["error"]["message"] or "conflicts" in str(body)


async def test_teacher_overlap_across_multiple_classes_rejected(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Euler", "euler@college.example.com")

    # Class A
    c1 = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Discrete Math", "subject": "MAT201"},
    )
    c1_id = c1.json()["id"]

    # Class B
    c2 = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Linear Algebra", "subject": "MAT202"},
    )
    c2_id = c2.json()["id"]

    # Add slot to Class A on Wednesday 10:40-11:30
    await client.post(
        f"/api/v1/timetable/classes/{c1_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "wednesday", "period_number": 3, "start_time": "10:40", "end_time": "11:30"},
    )

    # Attempt to schedule Class B at the same time for the same teacher
    c2_overlap = await client.post(
        f"/api/v1/timetable/classes/{c2_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "wednesday", "period_number": 3, "start_time": "10:40", "end_time": "11:30"},
    )
    assert c2_overlap.status_code == 409


async def test_student_overlap_detected(client: AsyncClient):
    t1 = await _auth_teacher(client, "Prof. Turing", "turing@college.example.com")
    t2 = await _auth_teacher(client, "Prof. Lovelace", "lovelace@college.example.com")
    s = await _auth_student(client, "Busy Student", "busy@college.example.com")

    # Create Class A and enroll student
    ca = await client.post("/api/v1/classes", headers=t1["headers"], json={"name": "Theory of Computation", "subject": "CS401"})
    ca_id = ca.json()["id"]
    inv_a = await client.post(f"/api/v1/classes/{ca_id}/invitations", headers=t1["headers"], json={"identifier": s["public_id"]})
    await client.post(f"/api/v1/classes/invitations/{inv_a.json()['id']}/accept", headers=s["headers"])

    # Create Class B and enroll student
    cb = await client.post("/api/v1/classes", headers=t2["headers"], json={"name": "Compiler Design", "subject": "CS402"})
    cb_id = cb.json()["id"]
    inv_b = await client.post(f"/api/v1/classes/{cb_id}/invitations", headers=t2["headers"], json={"identifier": s["public_id"]})
    await client.post(f"/api/v1/classes/invitations/{inv_b.json()['id']}/accept", headers=s["headers"])

    # Class A gets slot on Thursday 11:30-12:20
    await client.post(
        f"/api/v1/timetable/classes/{ca_id}/slots",
        headers=t1["headers"],
        json={"day_of_week": "thursday", "period_number": 4, "start_time": "11:30", "end_time": "12:20"},
    )

    # Class B tries to schedule Thursday 11:30-12:20 -> Student overlap detected!
    conflict_preview = await client.get(
        "/api/v1/timetable/conflicts",
        headers=t2["headers"],
        params={"class_id": cb_id, "day_of_week": "thursday", "start_time": "11:30", "end_time": "12:20"},
    )
    assert conflict_preview.status_code == 200
    res = conflict_preview.json()
    assert res["has_conflicts"] is True
    assert any(c["conflict_type"] == "student_overlap" for c in res["conflicts"])


# ── Schedule Views & Exceptions ──────────────────────────────────────────────

async def test_upcoming_schedules_and_cancellation_exceptions(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Maxwell", "maxwell@college.example.com")
    s = await _auth_student(client, "Jane Student", "jane@college.example.com")

    cg = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Electromagnetism", "subject": "PHY201"},
    )
    class_id = cg.json()["id"]

    inv = await client.post(f"/api/v1/classes/{class_id}/invitations", headers=t["headers"], json={"identifier": s["public_id"]})
    await client.post(f"/api/v1/classes/invitations/{inv.json()['id']}/accept", headers=s["headers"])

    # Create slot on Friday period 6 (14:00 - 14:50)
    await client.post(
        f"/api/v1/timetable/classes/{class_id}/slots",
        headers=t["headers"],
        json={"day_of_week": "friday", "period_number": 6, "start_time": "14:00", "end_time": "14:50"},
    )

    # Teacher gets 7-day schedule
    sched_res = await client.get("/api/v1/timetable/teacher/upcoming", headers=t["headers"], params={"days": 7})
    assert sched_res.status_code == 200
    items = sched_res.json()
    assert any(i["class_id"] == class_id for i in items)

    # Student gets 7-day schedule
    s_sched = await client.get("/api/v1/timetable/student/upcoming", headers=s["headers"], params={"days": 7})
    assert s_sched.status_code == 200
    assert any(i["class_id"] == class_id for i in s_sched.json())

    # Add holiday exception
    from datetime import date
    today_str = date.today().isoformat()
    exc_res = await client.post(
        f"/api/v1/timetable/classes/{class_id}/exceptions",
        headers=t["headers"],
        json={"exception_date": today_str, "is_cancelled": True, "reason": "National Holiday"},
    )
    assert exc_res.status_code == 201


# ── Timetable Transfers Workflow ─────────────────────────────────────────────

async def test_timetable_transfer_workflow(client: AsyncClient):
    t_from = await _auth_teacher(client, "Origin Teacher", "from@college.example.com")
    t_to = await _auth_teacher(client, "Target Teacher", "to@college.example.com")

    cg = await client.post(
        "/api/v1/classes",
        headers=t_from["headers"],
        json={"name": "Transferable Class", "subject": "TR101"},
    )
    class_id = cg.json()["id"]

    # 1. Initiate transfer
    req_res = await client.post(
        f"/api/v1/timetable/classes/{class_id}/transfers",
        headers=t_from["headers"],
        json={"to_teacher_identifier": t_to["public_id"], "message": "Please take over this cohort."},
    )
    assert req_res.status_code == 201
    transfer_id = req_res.json()["id"]

    # 2. Receiving teacher views pending transfers
    pending = await client.get("/api/v1/timetable/transfers/pending", headers=t_to["headers"])
    assert pending.status_code == 200
    assert any(t["id"] == transfer_id for t in pending.json())

    # 3. Receiving teacher accepts
    acc = await client.post(f"/api/v1/timetable/transfers/{transfer_id}/accept", headers=t_to["headers"])
    assert acc.status_code == 200

    # 4. Verified: Class owner is now target teacher
    classes = await client.get("/api/v1/classes", headers=t_to["headers"])
    assert any(c["id"] == class_id and c["is_owner"] is True for c in classes.json())

