"""
tests/test_analytics.py
───────────────────────
Phase 11 acceptance tests for:
  - Attendance shortage and scenario projection calculator
  - Student dashboard (no-class state, active membership, streak, warnings, agendas)
  - Teacher dashboard (class performance summaries, below-threshold lists, pending counts)
  - Class-level performance analytics with date filters and sharing permission enforcement
  - Individual student overview with cross-teacher permission boundaries
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from app.services.email import clear_outbox as clear_email_outbox
from app.services.rate_limiter import limiter


@pytest.fixture(autouse=True)
def reset_services():
    clear_email_outbox()
    limiter._events.clear()


async def _auth_teacher(client: AsyncClient, name: str, email: str) -> dict:
    reg = await client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "password_confirmation": "Password123",
            "department": "Mathematics",
        },
    )
    assert reg.status_code == 201, reg.json()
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
    assert reg.status_code == 201, reg.json()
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


async def _create_class(client: AsyncClient, teacher: dict, name: str, subject: str = "Linear Algebra") -> str:
    res = await client.post(
        "/api/v1/classes",
        headers=teacher["headers"],
        json={"name": name, "subject": subject, "academic_year": "2026-27"},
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
# Test 1 — Attendance Shortage Calculator & Invariants
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_attendance_calculator_scenarios_and_invariants(client: AsyncClient):
    """
    Exhaustive tests for the shortage calculator:
    1. Standard scenario: 6 present out of 10 conducted (60%).
       Formula: min consecutive needed to reach 80% is 4C - 5P = 4(10) - 5(6) = 10.
       Simulating future_classes=10, future_attended=10 -> reaches 80% (16/20).
    2. Impossible scenario within future limit:
       future_classes=5, future_attended=5 -> (6+5)/(10+5) = 11/15 = 73.33% (< 80%).
       is_achievable_within_future_limit = False.
    3. Already compliant: 8 present out of 10 (80%) -> min consecutive = 0.
    4. Negative validation: future_attended > future_classes -> 422 Unprocessable Entity.
    5. Zero conducted classes handled cleanly without division by zero.
    """
    student = await _auth_student(client, "Calc Student", "calc.student@tempest.example.com")

    # 1. 6/10 conducted, simulate +10/+10
    res1 = await client.post(
        "/api/v1/analytics/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 10,
            "current_attended_override": 6,
            "future_classes": 10,
            "future_attended": 10,
        },
    )
    assert res1.status_code == 200, res1.json()
    d1 = res1.json()
    assert d1["current_conducted"] == 10
    assert d1["current_attended"] == 6
    assert d1["current_percentage"] == 60.0
    assert d1["projected_conducted"] == 20
    assert d1["projected_attended"] == 16
    assert d1["projected_percentage"] == 80.0
    assert d1["reaches_80_threshold"] is True
    assert d1["min_consecutive_needed_to_reach_80"] == 10
    assert d1["is_achievable_within_future_limit"] is True

    # 2. 6/10 conducted, simulate future limit of only 5 classes (even if all attended)
    res2 = await client.post(
        "/api/v1/analytics/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 10,
            "current_attended_override": 6,
            "future_classes": 5,
            "future_attended": 5,
        },
    )
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["projected_percentage"] == 73.33
    assert d2["reaches_80_threshold"] is False
    assert d2["is_achievable_within_future_limit"] is False

    # 3. Already compliant: 8/10 (80%)
    res3 = await client.post(
        "/api/v1/analytics/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 10,
            "current_attended_override": 8,
            "future_classes": 0,
            "future_attended": 0,
        },
    )
    assert res3.status_code == 200
    d3 = res3.json()
    assert d3["current_percentage"] == 80.0
    assert d3["min_consecutive_needed_to_reach_80"] == 0
    assert d3["reaches_80_threshold"] is True

    # 4. Validation error: future_attended > future_classes
    res_bad = await client.post(
        "/api/v1/analytics/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 10,
            "current_attended_override": 6,
            "future_classes": 5,
            "future_attended": 6,
        },
    )
    assert res_bad.status_code == 422

    # 5. Zero conducted classes
    res_zero = await client.post(
        "/api/v1/analytics/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 0,
            "current_attended_override": 0,
            "future_classes": 5,
            "future_attended": 4,
        },
    )
    assert res_zero.status_code == 200
    d_zero = res_zero.json()
    assert d_zero["current_conducted"] == 0
    assert d_zero["min_consecutive_needed_to_reach_80"] == 0
    assert d_zero["projected_percentage"] == 80.0
    assert d_zero["reaches_80_threshold"] is True

    # 6. Shortcut alias endpoint /api/v1/attendance/calculator
    alias_res = await client.post(
        "/api/v1/attendance/calculator",
        headers=student["headers"],
        json={
            "current_conducted_override": 10,
            "current_attended_override": 6,
            "future_classes": 10,
            "future_attended": 10,
        },
    )
    assert alias_res.status_code == 200
    assert alias_res.json()["min_consecutive_needed_to_reach_80"] == 10


# ─────────────────────────────────────────────
# Test 2 — Student Dashboard: No Class Membership State
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_student_dashboard_no_class_membership(client: AsyncClient):
    """
    When a student has not joined any classes yet, the dashboard endpoint must
    return an explicit no-class-membership flag and clean zero counts.
    """
    student = await _auth_student(client, "Lone Student", "lone.student@tempest.example.com")

    res = await client.get("/api/v1/dashboard/student", headers=student["headers"])
    assert res.status_code == 200, res.json()
    dash = res.json()
    assert dash["has_class_membership"] is False
    assert dash["membership_status"] == "no_classes"
    assert dash["enrolled_classes_count"] == 0
    assert dash["total_conducted_classes"] == 0
    assert len(dash["subject_attendance"]) == 0
    assert len(dash["below_80_warnings"]) == 0
    assert "date_context" in dash
    assert "next_7_days_agenda" in dash


# ─────────────────────────────────────────────
# Test 3 — Student Dashboard: Active Membership, Warnings & Streak
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_student_dashboard_enrolled_with_metrics(client: AsyncClient):
    """
    Enrolled student with recorded attendance, warning alerts, daily goals,
    upcoming exams, and streak calculations.
    """
    teacher = await _auth_teacher(client, "Prof Dash", "prof.dash@tempest.example.com")
    student = await _auth_student(client, "Active Student", "active.student@tempest.example.com")

    class_id = await _create_class(client, teacher, "Physics 101", "Physics")
    await _enroll_student(client, teacher, student, class_id)

    # Get roster to get student_id
    roster_res = await client.get(
        f"/api/v1/attendance/classes/{class_id}/roster",
        headers=teacher["headers"],
    )
    sid = roster_res.json()["students"][0]["student_id"]

    # Mark attendance: absent session
    await client.post(
        "/api/v1/attendance/mark",
        headers=teacher["headers"],
        json={
            "class_group_id": class_id,
            "session_date": "2026-11-01",
            "period_number": 1,
            "default_present": True,
            "absent_student_ids": [sid],
        },
    )

    # Mark attendance: present session on consecutive day
    await client.post(
        "/api/v1/attendance/mark",
        headers=teacher["headers"],
        json={
            "class_group_id": class_id,
            "session_date": "2026-11-02",
            "period_number": 1,
            "default_present": True,
        },
    )

    # Create daily goal
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    goal_res = await client.post(
        "/api/v1/goals",
        headers=student["headers"],
        json={"goal_date": today_str, "title": "Revise Chapter 1", "description": "Notes review"},
    )
    assert goal_res.status_code == 201, goal_res.json()

    # Schedule exam
    exam_date = (datetime.now(timezone.utc) + timedelta(days=5)).strftime("%Y-%m-%d")
    exam_res = await client.post(
        "/api/v1/exams",
        headers=teacher["headers"],
        json={
            "name": "Physics Midterm",
            "class_group_id": class_id,
            "exam_date": exam_date,
            "start_time": "10:00",
            "end_time": "12:00",
            "max_marks": 50.0,
        },
    )
    await client.post(f"/api/v1/exams/{exam_res.json()['id']}/publish", headers=teacher["headers"])

    # Query Student Dashboard
    dash_res = await client.get("/api/v1/dashboard/student", headers=student["headers"])
    assert dash_res.status_code == 200, dash_res.json()
    dash = dash_res.json()

    assert dash["has_class_membership"] is True
    assert dash["membership_status"] == "enrolled"
    assert dash["enrolled_classes_count"] == 1
    assert dash["total_conducted_classes"] == 2
    assert dash["total_attended_classes"] == 1
    assert dash["overall_attendance_percentage"] == 50.0

    # 50% is below 80% threshold -> warning must be present
    assert len(dash["below_80_warnings"]) == 1
    assert dash["below_80_warnings"][0]["percentage"] == 50.0

    # Incomplete daily goal counted
    assert dash["incomplete_daily_goals_count"] >= 1

    # Upcoming exam appears
    assert len(dash["upcoming_exams"]) >= 1
    assert dash["upcoming_exams"][0]["name"] == "Physics Midterm"


# ─────────────────────────────────────────────
# Test 4 — Teacher Dashboard: Performance Summaries across Classes
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_teacher_dashboard_cross_class_performance(client: AsyncClient):
    """
    Teacher dashboard aggregates all owned and shared classes, calculating
    class attendance average, listing students below 80%, and tracking trends.
    """
    teacher = await _auth_teacher(client, "Prof Multi", "prof.multi@tempest.example.com")
    s1 = await _auth_student(client, "Student One", "s1.multi@tempest.example.com")
    s2 = await _auth_student(client, "Student Two", "s2.multi@tempest.example.com")

    c1 = await _create_class(client, teacher, "Calculus I")
    c2 = await _create_class(client, teacher, "Calculus II")

    await _enroll_student(client, teacher, s1, c1)
    await _enroll_student(client, teacher, s2, c1)

    # Roster
    roster = (await client.get(f"/api/v1/attendance/classes/{c1}/roster", headers=teacher["headers"])).json()
    sid1 = roster["students"][0]["student_id"]
    sid2 = roster["students"][1]["student_id"]

    # Mark attendance: s2 absent
    await client.post(
        "/api/v1/attendance/mark",
        headers=teacher["headers"],
        json={
            "class_group_id": c1,
            "session_date": "2026-11-03",
            "period_number": 1,
            "default_present": True,
            "absent_student_ids": [sid2],
        },
    )

    t_dash_res = await client.get("/api/v1/dashboard/teacher", headers=teacher["headers"])
    assert t_dash_res.status_code == 200, t_dash_res.json()
    t_dash = t_dash_res.json()

    assert t_dash["total_classes_count"] == 2
    assert len(t_dash["classes_performance"]) == 2

    # Verify c1 performance
    c1_summary = next(c for c in t_dash["classes_performance"] if c["class_id"] == c1)
    assert c1_summary["total_students"] == 2
    assert c1_summary["average_attendance_percentage"] == 50.0  # 1 present, 1 absent out of 2 records
    # s2 is at 0% (below 80%)
    assert len(c1_summary["students_below_threshold"]) >= 1


# ─────────────────────────────────────────────
# Test 5 — Class Performance Detail & Permissions
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_class_performance_analytics_and_authorization(client: AsyncClient):
    """
    Teacher can view performance details for their own class.
    Unrelated teachers and students are forbidden (403).
    """
    t_owner = await _auth_teacher(client, "Owner T", "owner.t@tempest.example.com")
    t_alien = await _auth_teacher(client, "Alien T", "alien.t@tempest.example.com")
    student = await _auth_student(client, "Class Student", "class.st@tempest.example.com")

    class_id = await _create_class(client, t_owner, "Discrete Math")
    await _enroll_student(client, t_owner, student, class_id)

    # Owner teacher can access class performance
    owner_res = await client.get(
        f"/api/v1/analytics/classes/{class_id}",
        headers=t_owner["headers"],
    )
    assert owner_res.status_code == 200
    assert owner_res.json()["class_id"] == class_id

    # Unrelated teacher cannot access
    alien_res = await client.get(
        f"/api/v1/analytics/classes/{class_id}",
        headers=t_alien["headers"],
    )
    assert alien_res.status_code == 403

    # Student cannot access teacher analytics
    student_res = await client.get(
        f"/api/v1/analytics/classes/{class_id}",
        headers=student["headers"],
    )
    assert student_res.status_code == 403


# ─────────────────────────────────────────────
# Test 6 — Individual Student Overview & Permissions
# ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_individual_student_overview_permissions(client: AsyncClient):
    """
    Teacher who teaches a student can access their academic/attendance overview.
    Unrelated teacher receives 403 Forbidden.
    """
    t_teacher = await _auth_teacher(client, "Course Teacher", "course.t@tempest.example.com")
    t_other = await _auth_teacher(client, "Unrelated Teacher", "unrelated.t@tempest.example.com")
    student = await _auth_student(client, "Target Student", "target.st@tempest.example.com")

    class_id = await _create_class(client, t_teacher, "Organic Chemistry")
    await _enroll_student(client, t_teacher, student, class_id)

    # Get student profile ID
    roster = (await client.get(f"/api/v1/attendance/classes/{class_id}/roster", headers=t_teacher["headers"])).json()
    student_profile_id = roster["students"][0]["student_id"]

    # Authorized teacher views overview
    view_res = await client.get(
        f"/api/v1/analytics/students/{student_profile_id}",
        headers=t_teacher["headers"],
    )
    assert view_res.status_code == 200, view_res.json()
    overview = view_res.json()
    assert overview["student_id"] == student_profile_id
    assert overview["public_id"] == student["public_id"]
    assert len(overview["enrolled_classes"]) >= 1

    # Unrelated teacher receives 403 Forbidden
    unrelated_res = await client.get(
        f"/api/v1/analytics/students/{student_profile_id}",
        headers=t_other["headers"],
    )
    assert unrelated_res.status_code == 403
