"""
tests/test_productivity.py
──────────────────────────
Phase 09 acceptance tests for personal to-dos, daily goals, focus study timer,
announcements (targeting, visibility, retraction audits), and dashboard summaries & 7-day agendas.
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
            "department": "Computer Science",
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
            "year_of_study": 3,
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


@pytest.mark.asyncio
async def test_todo_lifecycle_and_privacy(client: AsyncClient):
    """
    Test personal to-do CRUD, status transitions, and strict privacy scoping per user.
    """
    student1 = await _auth_student(client, "Alice Student", "alice.todo@tempest.example.com")
    student2 = await _auth_student(client, "Bob Student", "bob.todo@tempest.example.com")
    teacher = await _auth_teacher(client, "Prof Snape", "snape.todo@tempest.example.com")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 1. Student1 creates a to-do item
    res = await client.post(
        "/api/v1/todos",
        headers=student1["headers"],
        json={
            "title": "Complete Algorithms Problem Set 3",
            "description": "Dynamic programming problems",
            "due_date": today_str,
            "priority": "high",
        },
    )
    assert res.status_code == 201
    todo_a = res.json()
    assert todo_a["title"] == "Complete Algorithms Problem Set 3"
    assert todo_a["priority"] == "high"
    assert todo_a["status"] == "pending"
    assert todo_a["completed_at"] is None
    todo_id = todo_a["id"]

    # 2. Teacher creates a personal to-do item
    t_res = await client.post(
        "/api/v1/todos",
        headers=teacher["headers"],
        json={"title": "Grade Midterm Submissions", "priority": "urgent"},
    )
    assert t_res.status_code == 201
    teacher_todo = t_res.json()
    assert teacher_todo["title"] == "Grade Midterm Submissions"

    # 3. Student1 lists to-dos: only sees their own
    list_res = await client.get("/api/v1/todos", headers=student1["headers"])
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 1
    assert items[0]["id"] == todo_id

    # 4. Student2 cannot access or view Student1's to-do item
    s2_list = await client.get("/api/v1/todos", headers=student2["headers"])
    assert s2_list.status_code == 200
    assert len(s2_list.json()) == 0

    s2_patch = await client.patch(
        f"/api/v1/todos/{todo_id}",
        headers=student2["headers"],
        json={"title": "Malicious Tampering"},
    )
    assert s2_patch.status_code == 404

    s2_comp = await client.post(f"/api/v1/todos/{todo_id}/complete", headers=student2["headers"])
    assert s2_comp.status_code == 404

    s2_del = await client.delete(f"/api/v1/todos/{todo_id}", headers=student2["headers"])
    assert s2_del.status_code == 404

    # 5. Student1 updates to-do
    up_res = await client.patch(
        f"/api/v1/todos/{todo_id}",
        headers=student1["headers"],
        json={"title": "Complete Algorithms Problem Set 3 (Revised)", "priority": "urgent"},
    )
    assert up_res.status_code == 200
    assert up_res.json()["title"] == "Complete Algorithms Problem Set 3 (Revised)"
    assert up_res.json()["priority"] == "urgent"

    # 6. Student1 completes to-do
    comp_res = await client.post(f"/api/v1/todos/{todo_id}/complete", headers=student1["headers"])
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "completed"
    assert comp_res.json()["completed_at"] is not None

    # Filter by status
    pending_list = await client.get("/api/v1/todos?status=pending", headers=student1["headers"])
    assert len(pending_list.json()) == 0
    completed_list = await client.get("/api/v1/todos?status=completed", headers=student1["headers"])
    assert len(completed_list.json()) == 1

    # 7. Student1 reopens to-do
    reopen_res = await client.post(f"/api/v1/todos/{todo_id}/reopen", headers=student1["headers"])
    assert reopen_res.status_code == 200
    assert reopen_res.json()["status"] == "pending"
    assert reopen_res.json()["completed_at"] is None

    # 8. Student1 deletes to-do
    del_res = await client.delete(f"/api/v1/todos/{todo_id}", headers=student1["headers"])
    assert del_res.status_code == 200
    list_after = await client.get("/api/v1/todos", headers=student1["headers"])
    assert len(list_after.json()) == 0


@pytest.mark.asyncio
async def test_daily_goals_lifecycle_and_boundaries(client: AsyncClient):
    """
    Test daily goals creation, completion, reopening, and student-only authorization boundary.
    """
    student1 = await _auth_student(client, "Charlie Student", "charlie.goal@tempest.example.com")
    student2 = await _auth_student(client, "Diana Student", "diana.goal@tempest.example.com")
    teacher = await _auth_teacher(client, "Prof McGonagall", "mcgonagall.goal@tempest.example.com")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 1. Teacher cannot create daily goals (student-only feature)
    t_res = await client.post(
        "/api/v1/goals",
        headers=teacher["headers"],
        json={"goal_date": today_str, "title": "Review lecture slides"},
    )
    assert t_res.status_code == 403

    # 2. Student1 creates daily goal
    s1_res = await client.post(
        "/api/v1/goals",
        headers=student1["headers"],
        json={
            "goal_date": today_str,
            "title": "Solve 5 LeetCode problems",
            "description": "Focus on Graphs & Trees",
        },
    )
    assert s1_res.status_code == 201
    goal = s1_res.json()
    assert goal["title"] == "Solve 5 LeetCode problems"
    assert goal["is_completed"] is False
    assert goal["completed_at"] is None
    goal_id = goal["id"]

    # 3. Student2 cannot modify or access Student1's daily goal
    s2_comp = await client.post(f"/api/v1/goals/{goal_id}/complete", headers=student2["headers"])
    assert s2_comp.status_code == 404

    s2_del = await client.delete(f"/api/v1/goals/{goal_id}", headers=student2["headers"])
    assert s2_del.status_code == 404

    # 4. Student1 marks goal completed
    comp_res = await client.post(f"/api/v1/goals/{goal_id}/complete", headers=student1["headers"])
    assert comp_res.status_code == 200
    assert comp_res.json()["is_completed"] is True
    assert comp_res.json()["completed_at"] is not None

    # Filter by completion status
    active_goals = await client.get("/api/v1/goals?is_completed=false", headers=student1["headers"])
    assert len(active_goals.json()) == 0
    done_goals = await client.get("/api/v1/goals?is_completed=true", headers=student1["headers"])
    assert len(done_goals.json()) == 1

    # 5. Student1 reopens goal
    reopen_res = await client.post(f"/api/v1/goals/{goal_id}/reopen", headers=student1["headers"])
    assert reopen_res.status_code == 200
    assert reopen_res.json()["is_completed"] is False
    assert reopen_res.json()["completed_at"] is None

    # 6. Student1 deletes goal
    del_res = await client.delete(f"/api/v1/goals/{goal_id}", headers=student1["headers"])
    assert del_res.status_code == 200
    list_after = await client.get("/api/v1/goals", headers=student1["headers"])
    assert len(list_after.json()) == 0


@pytest.mark.asyncio
async def test_timer_lifecycle_and_break_calculations(client: AsyncClient):
    """
    Test focus timer state transitions (configure, start, pause, resume, reset, complete),
    break tracking (5m/10m without auto-resume), timestamp arithmetic, and preferences.
    """
    student = await _auth_student(client, "Evan Student", "evan.timer@tempest.example.com")
    other_user = await _auth_student(client, "Fiona Student", "fiona.timer@tempest.example.com")

    # 1. Timer preferences: defaults, update
    pref_res = await client.get("/api/v1/timer/preferences", headers=student["headers"])
    assert pref_res.status_code == 200
    pref = pref_res.json()
    assert pref["default_duration_minutes"] == 25
    assert pref["short_break_minutes"] == 5
    assert pref["long_break_minutes"] == 10

    pref_up = await client.put(
        "/api/v1/timer/preferences",
        headers=student["headers"],
        json={
            "default_duration_minutes": 30,
            "short_break_minutes": 5,
            "long_break_minutes": 15,
            "sound_enabled": False,
        },
    )
    assert pref_up.status_code == 200
    assert pref_up.json()["default_duration_minutes"] == 30
    assert pref_up.json()["long_break_minutes"] == 15

    # 2. Get active timer (auto-provisions with user preference 30m = 1800s)
    act_res = await client.get("/api/v1/timer/active", headers=student["headers"])
    assert act_res.status_code == 200
    timer = act_res.json()
    assert timer["status"] == "configured"
    assert timer["target_duration_seconds"] == 1800
    assert timer["elapsed_seconds"] == 0
    assert timer["remaining_seconds"] == 1800
    assert timer["is_break_active"] is False

    # 3. Configure custom duration (e.g. 1500s = 25m) with subject
    cfg_res = await client.post(
        "/api/v1/timer/configure",
        headers=student["headers"],
        json={"target_duration_seconds": 1500, "subject": "Data Structures"},
    )
    assert cfg_res.status_code == 200
    timer = cfg_res.json()
    assert timer["target_duration_seconds"] == 1500
    assert timer["subject"] == "Data Structures"
    assert timer["status"] == "configured"

    # 4. Start timer
    start_res = await client.post("/api/v1/timer/start", headers=student["headers"])
    assert start_res.status_code == 200
    timer = start_res.json()
    assert timer["status"] == "running"
    assert timer["started_at"] is not None
    assert timer["last_resumed_at"] is not None

    # Idempotent start: starting an already running timer returns current state
    start_again = await client.post("/api/v1/timer/start", headers=student["headers"])
    assert start_again.status_code == 200
    assert start_again.json()["status"] == "running"

    # 5. Pause timer with a 5-minute break
    pause_res = await client.post(
        "/api/v1/timer/pause",
        headers=student["headers"],
        json={"break_type": "short_5min"},
    )
    assert pause_res.status_code == 200
    timer = pause_res.json()
    assert timer["status"] == "paused"
    assert timer["break_type"] == "short_5min"
    assert timer["is_break_active"] is True
    assert timer["remaining_seconds"] <= 1500

    # Idempotent pause: pausing an already paused timer returns current paused state
    pause_again = await client.post(
        "/api/v1/timer/pause",
        headers=student["headers"],
        json={"break_type": "short_5min"},
    )
    assert pause_again.status_code == 200
    assert pause_again.json()["status"] == "paused"

    # 6. Resume timer explicitly (no auto-resume)
    resume_res = await client.post("/api/v1/timer/resume", headers=student["headers"])
    assert resume_res.status_code == 200
    timer = resume_res.json()
    assert timer["status"] == "running"
    assert timer["is_break_active"] is False

    # Idempotent resume: resuming an already running timer returns current state
    resume_again = await client.post("/api/v1/timer/resume", headers=student["headers"])
    assert resume_again.status_code == 200
    assert resume_again.json()["status"] == "running"

    # 7. Pause again with 10-minute break
    pause_long = await client.post(
        "/api/v1/timer/pause",
        headers=student["headers"],
        json={"break_type": "long_10min"},
    )
    assert pause_long.status_code == 200
    assert pause_long.json()["break_type"] == "long_10min"
    assert pause_long.json()["is_break_active"] is True

    # 8. Reset timer
    reset_res = await client.post("/api/v1/timer/reset", headers=student["headers"])
    assert reset_res.status_code == 200
    timer = reset_res.json()
    assert timer["status"] in ("reset", "configured")
    assert timer["elapsed_seconds"] == 0
    assert timer["remaining_seconds"] == 1500
    assert timer["is_break_active"] is False

    # 9. Start and complete timer
    await client.post("/api/v1/timer/start", headers=student["headers"])
    comp_res = await client.post("/api/v1/timer/complete", headers=student["headers"])
    assert comp_res.status_code == 200
    timer = comp_res.json()
    assert timer["status"] == "completed"
    assert timer["completed_at"] is not None

    # Invalid state transition: cannot pause a completed timer
    bad_pause = await client.post(
        "/api/v1/timer/pause",
        headers=student["headers"],
        json={"break_type": "short_5min"},
    )
    assert bad_pause.status_code == 400

    # 10. Privacy check: other user has distinct timer session
    other_timer = await client.get("/api/v1/timer/active", headers=other_user["headers"])
    assert other_timer.status_code == 200
    assert other_timer.json()["id"] != timer["id"]
    assert other_timer.json()["status"] == "configured"


@pytest.mark.asyncio
async def test_announcement_targeting_and_membership_visibility(client: AsyncClient):
    """
    Test announcement creation, targeting (broadcast vs class-specific),
    draft/published states, dynamic visibility on class membership change,
    and teacher retraction with audit logs.
    """
    teacher = await _auth_teacher(client, "Prof Lupin", "lupin.ann@tempest.example.com")
    other_teacher = await _auth_teacher(client, "Prof Sprout", "sprout.ann@tempest.example.com")
    student1 = await _auth_student(client, "George Student", "george.ann@tempest.example.com")
    student2 = await _auth_student(client, "Hannah Student", "hannah.ann@tempest.example.com")

    # 1. Setup classes
    # Class 1: Defense Against the Dark Arts (Teacher: Lupin, Student1 enrolled)
    c1_res = await client.post(
        "/api/v1/classes",
        headers=teacher["headers"],
        json={"name": "DADA Class", "subject": "Defense Against the Dark Arts"},
    )
    assert c1_res.status_code == 201
    c1_id = c1_res.json()["id"]

    # Class 2: Herbology (Teacher: Sprout, Student2 enrolled)
    c2_res = await client.post(
        "/api/v1/classes",
        headers=other_teacher["headers"],
        json={"name": "Herbology Class", "subject": "Botany"},
    )
    assert c2_res.status_code == 201
    c2_id = c2_res.json()["id"]

    # Student 1 joins Class 1
    await _enroll_student(client, teacher, student1, c1_id)

    # Student 2 joins Class 2
    await _enroll_student(client, other_teacher, student2, c2_id)

    # 2. Authorization boundary: Teacher Lupin cannot target Class 2 (owned by Sprout)
    bad_target = await client.post(
        "/api/v1/announcements",
        headers=teacher["headers"],
        json={
            "title": "Unauthorized Class Announcement",
            "body": "This should fail",
            "target_scope": "class_specific",
            "class_group_ids": [c2_id],
        },
    )
    assert bad_target.status_code == 403

    # 3. Teacher Lupin creates a DRAFT announcement for Class 1
    draft_res = await client.post(
        "/api/v1/announcements",
        headers=teacher["headers"],
        json={
            "title": "DADA Exam Preparation",
            "body": "Review chapter 4 on boggarts",
            "target_scope": "class_specific",
            "class_group_ids": [c1_id],
            "publish_now": False,
        },
    )
    assert draft_res.status_code == 201
    draft_ann = draft_res.json()
    assert draft_ann["status"] == "draft"
    draft_id = draft_ann["id"]

    # Student 1 does NOT see draft announcement
    s1_list = await client.get("/api/v1/announcements", headers=student1["headers"])
    assert not any(a["id"] == draft_id for a in s1_list.json())

    # 4. Teacher Lupin publishes the announcement
    pub_res = await client.post(
        f"/api/v1/announcements/{draft_id}/publish",
        headers=teacher["headers"],
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"
    assert pub_res.json()["published_at"] is not None

    # Student 1 in Class 1 sees the published announcement
    s1_list2 = await client.get("/api/v1/announcements", headers=student1["headers"])
    assert any(a["id"] == draft_id for a in s1_list2.json())

    # Student 2 in Class 2 does NOT see the announcement
    s2_list = await client.get("/api/v1/announcements", headers=student2["headers"])
    assert not any(a["id"] == draft_id for a in s2_list.json())

    # 5. Teacher Lupin creates a BROADCAST announcement (`all_students`)
    bcast_res = await client.post(
        "/api/v1/announcements",
        headers=teacher["headers"],
        json={
            "title": "Library Hours Extended",
            "body": "Library is now open until 10 PM on weekdays",
            "target_scope": "all_students",
            "publish": True,
        },
    )
    assert bcast_res.status_code == 201
    bcast_id = bcast_res.json()["id"]

    # Both Student 1 and Student 2 see the broadcast announcement
    assert any(a["id"] == bcast_id for a in (await client.get("/api/v1/announcements", headers=student1["headers"])).json())
    assert any(a["id"] == bcast_id for a in (await client.get("/api/v1/announcements", headers=student2["headers"])).json())

    # 6. Dynamic membership check: Student 1 leaves Class 1
    leave_res = await client.post(f"/api/v1/classes/{c1_id}/leave", headers=student1["headers"])
    assert leave_res.status_code == 200

    # Student 1 no longer sees the Class 1 announcement
    s1_list3 = await client.get("/api/v1/announcements", headers=student1["headers"])
    assert not any(a["id"] == draft_id for a in s1_list3.json())
    # But still sees the broadcast announcement
    assert any(a["id"] == bcast_id for a in s1_list3.json())

    # 7. Teacher Lupin updates announcement (audit entry logged)
    up_res = await client.patch(
        f"/api/v1/announcements/{bcast_id}",
        headers=teacher["headers"],
        json={"title": "Library Hours Extended (Correction: 11 PM)", "reason": "Corrected closing time"},
    )
    assert up_res.status_code == 200
    assert "Correction: 11 PM" in up_res.json()["title"]
    assert len(up_res.json()["audit_history"]) >= 1

    # 8. Teacher retraction with mandatory justification
    # Other teacher cannot retract Lupin's announcement
    bad_retract = await client.post(
        f"/api/v1/announcements/{bcast_id}/retract",
        headers=other_teacher["headers"],
        json={"reason": "Not my announcement"},
    )
    assert bad_retract.status_code == 403

    # Retraction without reason fails validation
    empty_retract = await client.post(
        f"/api/v1/announcements/{bcast_id}/retract",
        headers=teacher["headers"],
        json={"reason": ""},
    )
    assert empty_retract.status_code == 422

    # Legitimate retraction
    retract_res = await client.post(
        f"/api/v1/announcements/{bcast_id}/retract",
        headers=teacher["headers"],
        json={"reason": "Library renovations rescheduled"},
    )
    assert retract_res.status_code == 200
    assert retract_res.json()["status"] == "archived"

    # Default list excludes retracted announcement
    s2_list_after = await client.get("/api/v1/announcements", headers=student2["headers"])
    assert not any(a["id"] == bcast_id for a in s2_list_after.json())

    # Including archived returns it
    s2_archived = await client.get("/api/v1/announcements?include_archived=true", headers=student2["headers"])
    assert any(a["id"] == bcast_id for a in s2_archived.json())


@pytest.mark.asyncio
async def test_dashboard_summary_and_7day_agenda(client: AsyncClient):
    """
    Test read-only dashboard aggregate summaries and next-7-day agendas
    derived canonically from tasks, goals, classes, timetable slots, exams, and assignments.
    """
    teacher = await _auth_teacher(client, "Prof Flitwick", "flitwick.dash@tempest.example.com")
    student = await _auth_student(client, "Ian Student", "ian.dash@tempest.example.com")

    today = datetime.now(timezone.utc)
    today_str = today.strftime("%Y-%m-%d")
    tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")

    # 1. Setup class and enroll student
    c_res = await client.post(
        "/api/v1/classes",
        headers=teacher["headers"],
        json={"name": "Charms 101", "subject": "Charms"},
    )
    class_id = c_res.json()["id"]

    await _enroll_student(client, teacher, student, class_id)

    # 2. Student adds personal to-dos: 1 pending, 1 completed
    t1 = await client.post(
        "/api/v1/todos",
        headers=student["headers"],
        json={"title": "Pending Task 1", "priority": "medium"},
    )
    t2 = await client.post(
        "/api/v1/todos",
        headers=student["headers"],
        json={"title": "Task To Complete", "priority": "low"},
    )
    await client.post(f"/api/v1/todos/{t2.json()['id']}/complete", headers=student["headers"])

    # 3. Student adds daily goals: 1 pending, 1 completed
    g1 = await client.post(
        "/api/v1/goals",
        headers=student["headers"],
        json={"goal_date": today_str, "title": "Incomplete Daily Goal"},
    )
    g2 = await client.post(
        "/api/v1/goals",
        headers=student["headers"],
        json={"goal_date": today_str, "title": "Completed Daily Goal"},
    )
    await client.post(f"/api/v1/goals/{g2.json()['id']}/complete", headers=student["headers"])

    # 4. Teacher creates an assignment with due date tomorrow
    assn_res = await client.post(
        "/api/v1/assignments",
        headers=teacher["headers"],
        json={
            "class_group_id": class_id,
            "title": "Levitation Essay",
            "due_date": tomorrow_str,
            "publish": True,
        },
    )
    assert assn_res.status_code == 201

    # 5. Teacher creates an exam with scheduled date tomorrow
    exam_res = await client.post(
        "/api/v1/exams",
        headers=teacher["headers"],
        json={
            "class_group_id": class_id,
            "name": "Midterm Charm Practical",
            "exam_date": tomorrow_str,
            "start_time": "10:00",
            "end_time": "11:30",
            "max_marks": 100,
            "publish": True,
        },
    )
    assert exam_res.status_code == 201

    # 6. Verify Student Dashboard Summary
    s_sum_res = await client.get("/api/v1/dashboard/summary", headers=student["headers"])
    assert s_sum_res.status_code == 200
    s_sum = s_sum_res.json()
    assert s_sum["role"] == "student"
    assert s_sum["pending_todos_count"] == 1
    assert s_sum["completed_todos_count"] == 1
    assert s_sum["incomplete_daily_goals_count"] == 1
    assert s_sum["completed_daily_goals_count"] == 1
    assert s_sum["pending_assignments_count"] >= 1

    # 7. Verify Teacher Dashboard Summary
    t_sum_res = await client.get("/api/v1/dashboard/summary", headers=teacher["headers"])
    assert t_sum_res.status_code == 200
    t_sum = t_sum_res.json()
    assert t_sum["role"] == "teacher"
    assert t_sum["classes_count"] >= 1
    assert t_sum["upcoming_exams_count"] >= 1

    # 8. Verify Student and Teacher 7-day agendas
    s_agenda_res = await client.get("/api/v1/dashboard/agenda", headers=student["headers"])
    assert s_agenda_res.status_code == 200
    s_agenda = s_agenda_res.json()
    assert s_agenda["total_items"] >= 2  # at least the exam and the assignment
    types = [item["item_type"] for item in s_agenda["items"]]
    assert "exam" in types
    assert "assignment" in types

    t_agenda_res = await client.get("/api/v1/dashboard/agenda", headers=teacher["headers"])
    assert t_agenda_res.status_code == 200
    t_agenda = t_agenda_res.json()
    assert t_agenda["total_items"] >= 2
