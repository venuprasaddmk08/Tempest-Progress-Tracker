"""
tests/test_attendance.py
────────────────────────
Phase 06 acceptance tests for attendance marking, roster inspection,
audited corrections, subject-wise analytics, weighted aggregations,
80% threshold warnings, calendar view, absence notices, and appeals.
"""
from __future__ import annotations

from datetime import datetime, timezone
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


# ── Roster Inspection & Search ───────────────────────────────────────────────

async def test_roster_query_and_search(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Roster", "prof.roster@college.example.com")
    s1 = await _auth_student(client, "Alice Wonder", "alice.w@student.example.com")
    s2 = await _auth_student(client, "Bob Builder", "bob.b@student.example.com")

    # Create class
    c_res = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Algorithms", "subject": "CS301", "academic_year": "2026-2027"},
    )
    assert c_res.status_code == 201
    class_id = c_res.json()["id"]

    # Enroll both students
    await _enroll_student(client, t, s1, class_id)
    await _enroll_student(client, t, s2, class_id)

    # 1. Full roster
    roster_res = await client.get(f"/api/v1/attendance/classes/{class_id}/roster", headers=t["headers"])
    assert roster_res.status_code == 200
    roster_data = roster_res.json()
    assert roster_data["total_students"] == 2
    assert len(roster_data["students"]) == 2

    # 2. Search by student name
    search_res = await client.get(
        f"/api/v1/attendance/classes/{class_id}/roster?search=Alice", headers=t["headers"]
    )
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert search_data["total_students"] == 1
    assert search_data["students"][0]["full_name"] == "Alice Wonder"

    # 3. Student cannot view roster
    st_roster = await client.get(f"/api/v1/attendance/classes/{class_id}/roster", headers=s1["headers"])
    assert st_roster.status_code == 403


# ── Bulk Attendance Marking & Duplicate Prevention ───────────────────────────

async def test_bulk_mark_attendance_and_duplicate_prevention(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Bulk", "prof.bulk@college.example.com")
    t_other = await _auth_teacher(client, "Prof Other", "prof.other@college.example.com")
    s1 = await _auth_student(client, "Charlie Day", "charlie@student.example.com")
    s2 = await _auth_student(client, "Dana Scully", "dana@student.example.com")

    c_res = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Database Systems", "subject": "CS401", "academic_year": "2026-2027"},
    )
    class_id = c_res.json()["id"]

    await _enroll_student(client, t, s1, class_id)
    await _enroll_student(client, t, s2, class_id)

    # Get roster to obtain student profile IDs
    roster = (await client.get(f"/api/v1/attendance/classes/{class_id}/roster", headers=t["headers"])).json()
    sid1 = roster["students"][0]["student_id"]
    sid2 = roster["students"][1]["student_id"]

    # 1. Student attempts to mark attendance -> 403
    st_mark = await client.post(
        "/api/v1/attendance/mark",
        headers=s1["headers"],
        json={"class_group_id": class_id, "session_date": "2026-11-10", "period_number": 1},
    )
    assert st_mark.status_code == 403

    # 2. Unauthorized teacher attempts to mark -> 403
    other_mark = await client.post(
        "/api/v1/attendance/mark",
        headers=t_other["headers"],
        json={"class_group_id": class_id, "session_date": "2026-11-10", "period_number": 1},
    )
    assert other_mark.status_code == 403

    # 3. Authorized teacher bulk marks: default_present=True, sid2 absent
    mark_res = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": class_id,
            "session_date": "2026-11-10",
            "period_number": 1,
            "default_present": True,
            "absent_student_ids": [sid2],
        },
    )
    assert mark_res.status_code == 201
    mark_data = mark_res.json()
    assert mark_data["total_records"] == 2
    assert mark_data["present_count"] == 1
    assert mark_data["absent_count"] == 1

    records_by_sid = {r["student_id"]: r["state"] for r in mark_data["records"]}
    assert records_by_sid[sid1] == "present"
    assert records_by_sid[sid2] == "absent"

    # 4. Duplicate mark for same class, date, and period returns 409 Conflict
    dup_res = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": class_id,
            "session_date": "2026-11-10",
            "period_number": 1,
            "default_present": True,
        },
    )
    assert dup_res.status_code == 409


# ── Audited Correction Workflow ──────────────────────────────────────────────

async def test_attendance_correction_audit_trail(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Audit", "prof.audit@college.example.com")
    s = await _auth_student(client, "Eve Polastri", "eve@student.example.com")

    c_res = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Cybersecurity", "subject": "CS505"},
    )
    class_id = c_res.json()["id"]
    await _enroll_student(client, t, s, class_id)

    roster = (await client.get(f"/api/v1/attendance/classes/{class_id}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    # Mark Eve absent
    mark_res = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": class_id,
            "session_date": "2026-11-12",
            "period_number": 2,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )
    rec = mark_res.json()["records"][0]
    rec_id = rec["id"]
    assert rec["state"] == "absent"

    # Teacher corrects to present with reason
    correct_res = await client.patch(
        f"/api/v1/attendance/records/{rec_id}",
        headers=t["headers"],
        json={"new_state": "present", "reason": "Medical certificate verified"},
    )
    assert correct_res.status_code == 200
    assert correct_res.json()["state"] == "present"

    # Check audit log
    audit_res = await client.get(f"/api/v1/attendance/records/{rec_id}/audits", headers=t["headers"])
    assert audit_res.status_code == 200
    audits = audit_res.json()
    assert len(audits) >= 1
    assert audits[0]["from_state"] == "absent"
    assert audits[0]["to_state"] == "present"
    assert audits[0]["reason"] == "Medical certificate verified"
    assert audits[0]["actor_name"] == "Prof Audit"

    # Student can also view audit history for their own record
    st_audit = await client.get(f"/api/v1/attendance/records/{rec_id}/audits", headers=s["headers"])
    assert st_audit.status_code == 200
    assert len(st_audit.json()) >= 1


# ── Denominator Rules, Weighted Aggregation & 80% Threshold Warnings ─────────

async def test_summary_weighted_aggregation_and_80_percent_warning(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Math", "prof.math@college.example.com")
    s = await _auth_student(client, "Frank Castle", "frank@student.example.com")

    # Class 1: Discrete Math (CS101) - 3 sessions
    c1 = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Discrete Math", "subject": "CS101"}
    )).json()["id"]
    await _enroll_student(client, t, s, c1)

    # Class 2: Physics (PHY101) - 1 session
    c2 = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Physics", "subject": "PHY101"}
    )).json()["id"]
    await _enroll_student(client, t, s, c2)

    roster = (await client.get(f"/api/v1/attendance/classes/{c1}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    # CS101: 3 sessions. Frank present for 2, absent for 1 -> 2/3 = 66.67%
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c1, "session_date": "2026-11-01", "period_number": 1, "default_present": True},
    )
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c1, "session_date": "2026-11-02", "period_number": 1, "default_present": True},
    )
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": c1,
            "session_date": "2026-11-03",
            "period_number": 1,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )

    # PHY101: 1 session. Frank present -> 1/1 = 100.0%
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c2, "session_date": "2026-11-04", "period_number": 2, "default_present": True},
    )

    # Student requests summary
    sum_res = await client.get("/api/v1/attendance/summary", headers=s["headers"])
    assert sum_res.status_code == 200
    summary = sum_res.json()

    # CS101: 66.67% (below 80%)
    # PHY101: 100.0%
    # If simple mean was used: (66.67 + 100.0) / 2 = 83.335%
    # But weighted aggregate MUST be used:
    # Total conducted: 3 + 1 = 4
    # Total attended: 2 + 1 = 3
    # Weighted overall % = 3 / 4 * 100 = 75.0%
    assert summary["overall"]["conducted_classes"] == 4
    assert summary["overall"]["attended_classes"] == 3
    assert summary["overall"]["percentage"] == 75.0

    # Below 80% threshold verification
    assert summary["has_warning"] is True
    assert len(summary["below_80_warnings"]) == 1
    w = summary["below_80_warnings"][0]
    assert w["subject"] == "CS101"
    assert w["percentage"] == 66.67
    assert w["shortage_classes"] == 1  # 80% of 3 is 2.4 -> ceil = 3. 3 - 2 = 1 shortage
    assert "below 80% minimum requirement" in w["message"]


# ── Approved Leave Policy & Streak Boundaries ────────────────────────────────

async def test_leave_policy_and_attendance_streak(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Streak", "prof.streak@college.example.com")
    s = await _auth_student(client, "Grace Hopper", "grace@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Compilers", "subject": "CS601"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    # Day 1: Present
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c, "session_date": "2026-11-01", "period_number": 1, "default_present": True},
    )
    # Day 2: Present
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c, "session_date": "2026-11-02", "period_number": 1, "default_present": True},
    )

    # Check streak: 2 days
    res1 = (await client.get("/api/v1/attendance/summary", headers=s["headers"])).json()
    assert res1["overall"]["streak_days"] == 2

    # Day 3: Absent -> breaks streak
    await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "session_date": "2026-11-03",
            "period_number": 1,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )
    res2 = (await client.get("/api/v1/attendance/summary", headers=s["headers"])).json()
    assert res2["overall"]["streak_days"] == 0

    # Day 4: Present -> new streak of 1 day
    mark_d4 = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={"class_group_id": c, "session_date": "2026-11-04", "period_number": 1, "default_present": True},
    )
    res3 = (await client.get("/api/v1/attendance/summary", headers=s["headers"])).json()
    assert res3["overall"]["streak_days"] == 1

    # Leave Policy test:
    # Correct Day 4 record to "excused"
    d4_rec_id = mark_d4.json()["records"][0]["id"]
    await client.patch(
        f"/api/v1/attendance/records/{d4_rec_id}",
        headers=t["headers"],
        json={"new_state": "excused", "reason": "Approved medical leave"},
    )
    res4 = (await client.get("/api/v1/attendance/summary", headers=s["headers"])).json()
    # Excused class is not counted as attended
    assert res4["overall"]["excused_classes"] == 1
    assert "Approved leave (excused) is preserved in raw counts" in res4["overall"]["leave_policy"]


# ── Monthly Calendar View & Absence Notices ──────────────────────────────────

async def test_calendar_and_absence_notices(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Cal", "prof.cal@college.example.com")
    s = await _auth_student(client, "Hannah Abbott", "hannah@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Herbology", "subject": "BIO101"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Mark Hannah absent on today period 1
    mark_res = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "session_date": today,
            "period_number": 1,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )
    rec_id = mark_res.json()["records"][0]["id"]

    # 1. Absence Notice must exist and expire at end of local day
    notices_res = await client.get("/api/v1/attendance/notices", headers=s["headers"])
    assert notices_res.status_code == 200
    notices = notices_res.json()
    assert len(notices) >= 1
    n = notices[0]
    assert n["attendance_record_id"] == rec_id
    assert n["expires_at"] == f"{today}T23:59:59Z"
    assert n["is_active"] is True

    # 2. Monthly Calendar inspection
    now_dt = datetime.now(timezone.utc)
    cal_res = await client.get(f"/api/v1/attendance/calendar?year={now_dt.year}&month={now_dt.month}", headers=s["headers"])
    assert cal_res.status_code == 200
    cal_data = cal_res.json()
    assert today in cal_data["days"]
    day_entry = cal_data["days"][today]
    assert day_entry["overall_status"] == "absent"
    assert day_entry["color_code"] == "red"
    assert day_entry["color_hex"] == "#EF4444"
    assert day_entry["classes"][0]["status"] == "absent"


# ── Attendance Appeals Workflow ──────────────────────────────────────────────

async def test_attendance_appeals_lifecycle(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Appeals", "prof.appeals@college.example.com")
    s = await _auth_student(client, "Ian Malcolm", "ian@student.example.com")
    s_other = await _auth_student(client, "Other Student", "other.st@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Chaos Theory", "subject": "MATH404"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    sid = roster["students"][0]["student_id"]

    # Mark Ian absent
    mark_res = await client.post(
        "/api/v1/attendance/mark",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "session_date": "2026-11-08",
            "period_number": 3,
            "default_present": False,
            "absent_student_ids": [sid],
        },
    )
    rec_id = mark_res.json()["records"][0]["id"]

    # 1. Other student cannot appeal Ian's record -> 403
    forbidden_appeal = await client.post(
        "/api/v1/attendance/appeals",
        headers=s_other["headers"],
        json={"attendance_record_id": rec_id, "reason": "I was actually present"},
    )
    assert forbidden_appeal.status_code == 403

    # 2. Ian submits appeal
    appeal_res = await client.post(
        "/api/v1/attendance/appeals",
        headers=s["headers"],
        json={
            "attendance_record_id": rec_id,
            "reason": "Was representing university at tech symposium",
            "note": "Dean permission letter attached",
        },
    )
    assert appeal_res.status_code == 201
    appeal = appeal_res.json()
    appeal_id = appeal["id"]
    assert appeal["status"] == "pending"

    # 3. Duplicate appeal on same record is rejected with 409 Conflict
    dup_appeal = await client.post(
        "/api/v1/attendance/appeals",
        headers=s["headers"],
        json={"attendance_record_id": rec_id, "reason": "Submitting again"},
    )
    assert dup_appeal.status_code == 409

    # 4. Teacher decides appeal -> upheld
    decision_res = await client.post(
        f"/api/v1/attendance/appeals/{appeal_id}/decision",
        headers=t["headers"],
        json={"decision": "upheld", "reviewer_note": "Dean letter confirmed"},
    )
    assert decision_res.status_code == 200
    decided = decision_res.json()
    assert decided["status"] == "upheld"
    assert decided["reviewer_note"] == "Dean letter confirmed"

    # 5. Verify record was automatically corrected to present
    summary_after = (await client.get("/api/v1/attendance/summary", headers=s["headers"])).json()
    assert summary_after["overall"]["attended_classes"] == 1
    assert summary_after["overall"]["absent_classes"] == 0

    # 6. Verify audit history was automatically logged for the appeal correction
    audits_res = await client.get(f"/api/v1/attendance/records/{rec_id}/audits", headers=t["headers"])
    assert audits_res.status_code == 200
    audits = audits_res.json()
    assert len(audits) >= 1
    assert audits[0]["to_state"] == "present"
    assert "Appeal upheld" in audits[0]["reason"]
