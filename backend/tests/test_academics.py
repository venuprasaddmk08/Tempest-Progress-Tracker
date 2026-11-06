"""
tests/test_academics.py
───────────────────────
Phase 08 acceptance tests for examinations, custom exam names, marks grading,
draft/published visibility, audit history on marks correction, conflict detection,
subject performance summaries & trend analysis, assignments, and personal task completion.
"""
from __future__ import annotations

from decimal import Decimal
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
            "year_of_study": 3,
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


# ── 1. Custom Exam Names & Timetable Conflict Detection ──────────────────────

async def test_custom_exam_creation_and_conflict_detection(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Turing", "turing@college.example.com")
    s = await _auth_student(client, "Ada Lovelace", "ada@student.example.com")

    # Create Class 1
    c1 = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Algorithms", "subject": "CS301"}
    )).json()["id"]
    await _enroll_student(client, t, s, c1)

    # 1. Custom named exam without hardcoded label
    exam1_res = await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c1,
            "name": "Mid-Semester Theory Assessment Alpha",
            "subject": "CS301",
            "academic_term": "Spring 2026",
            "exam_type": "midterm",
            "max_marks": 75.0,
            "exam_date": "2026-11-20",
            "start_time": "10:00",
            "end_time": "12:00",
            "venue": "Hall A",
            "publish": True,
        },
    )
    assert exam1_res.status_code == 201
    exam1 = exam1_res.json()
    assert exam1["name"] == "Mid-Semester Theory Assessment Alpha"
    assert exam1["status"] == "published"
    assert exam1["is_published"] is True

    # 2. Schedule conflicting exam on the same day/time (10:30 to 11:30 overlaps with 10:00-12:00)
    conflict_res = await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c1,
            "name": "Practical Lab Exam",
            "subject": "CS301",
            "max_marks": 50.0,
            "exam_date": "2026-11-20",
            "start_time": "10:30",
            "end_time": "11:30",
        },
    )
    assert conflict_res.status_code == 409
    err = conflict_res.json()
    assert "error" in err or "message" in err

    # 3. Dedicated conflict check endpoint returns conflict details
    check_res = await client.post(
        f"/api/v1/exams/check-conflicts?class_group_id={c1}&exam_date=2026-11-20&start_time=10:30&end_time=11:30",
        headers=t["headers"],
    )
    assert check_res.status_code == 200
    chk = check_res.json()
    assert chk["has_conflicts"] is True
    assert chk["conflict_count"] >= 1
    assert chk["conflicts"][0]["conflict_type"] == "exam_overlap"

    # 4. Overriding conflict with ignore_conflicts=True succeeds
    override_res = await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c1,
            "name": "Practical Lab Exam",
            "subject": "CS301",
            "max_marks": 50.0,
            "exam_date": "2026-11-20",
            "start_time": "10:30",
            "end_time": "11:30",
            "ignore_conflicts": True,
        },
    )
    assert override_res.status_code == 201


# ── 2. Marks Validation & Draft vs Published Visibility ─────────────────────

async def test_marks_validation_and_draft_visibility(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Knuth", "knuth@college.example.com")
    s = await _auth_student(client, "Grace Hopper", "hopper@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Discrete Math", "subject": "CS201"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    student_id = roster["students"][0]["student_id"]

    exam = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Discrete Math Quiz 1",
            "max_marks": 50.0,
            "exam_date": "2026-11-25",
            "start_time": "09:00",
            "end_time": "10:00",
            "publish": True,
        },
    )).json()

    # 1. Negative marks rejected -> 422
    neg_res = await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": -5.0}]},
    )
    assert neg_res.status_code == 422

    # 2. Marks greater than maximum rejected -> 422
    over_res = await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 55.0}]},
    )
    assert over_res.status_code == 422

    # 3. Enter valid marks as draft (publish_now=False)
    draft_res = await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 42.5}], "publish_now": False},
    )
    assert draft_res.status_code == 200
    assert draft_res.json()[0]["is_published"] is False

    # 4. Student CANNOT view unpublished draft marks
    s_view_draft = await client.get(f"/api/v1/exams/{exam['id']}/marks", headers=s["headers"])
    assert s_view_draft.status_code == 200
    assert len(s_view_draft.json()) == 0

    # 5. Teacher publishes marks
    pub_res = await client.post(f"/api/v1/exams/{exam['id']}/marks/publish", headers=t["headers"])
    assert pub_res.status_code == 200
    assert pub_res.json()["newly_published_count"] == 1

    # 6. Student CAN now view their published mark
    s_view_pub = await client.get(f"/api/v1/exams/{exam['id']}/marks", headers=s["headers"])
    assert s_view_pub.status_code == 200
    assert len(s_view_pub.json()) == 1
    assert float(s_view_pub.json()[0]["marks_obtained"]) == 42.5
    assert float(s_view_pub.json()[0]["percentage"]) == 85.0


# ── 3. Auditable Marks Correction with Mandatory Justification ───────────────

async def test_published_marks_correction_requires_reason_and_audited(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Dijkstra", "dijkstra@college.example.com")
    s = await _auth_student(client, "John von Neumann", "neumann@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Data Structures", "subject": "CS202"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    student_id = roster["students"][0]["student_id"]

    exam = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Midterm Exam",
            "max_marks": 100.0,
            "exam_date": "2026-12-01",
            "start_time": "14:00",
            "end_time": "16:00",
            "publish": True,
        },
    )).json()

    # Enter and publish marks: 78/100
    mark_entry = (await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 78.0}], "publish_now": True},
    )).json()[0]
    mark_id = mark_entry["id"]

    # 1. Correcting published marks WITHOUT reason is rejected -> 422
    no_reason = await client.patch(
        f"/api/v1/marks/{mark_id}",
        headers=t["headers"],
        json={"marks_obtained": 84.0, "reason": "   "},
    )
    assert no_reason.status_code == 422

    # 2. Correcting published marks WITH valid reason succeeds -> 200
    corr_res = await client.patch(
        f"/api/v1/marks/{mark_id}",
        headers=t["headers"],
        json={"marks_obtained": 84.0, "reason": "Re-evaluation of Question 4 part (b)"},
    )
    assert corr_res.status_code == 200
    assert float(corr_res.json()["marks_obtained"]) == 84.0

    # 3. Audit trail contains both initial entry and correction
    audit_res = await client.get(f"/api/v1/marks/{mark_id}/audits", headers=t["headers"])
    assert audit_res.status_code == 200
    audits = audit_res.json()
    assert len(audits) >= 2
    corr_audit = next(a for a in audits if a["reason"] == "Re-evaluation of Question 4 part (b)")
    assert float(corr_audit["previous_marks"]) == 78.0
    assert float(corr_audit["new_marks"]) == 84.0


# ── 4. Subject Performance Trends with Missing/Unequal Scales ───────────────

async def test_subject_performance_trend_with_unequal_scales(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Gauss", "gauss@college.example.com")
    s = await _auth_student(client, "Emmy Noether", "noether@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Linear Algebra", "subject": "MATH201"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    student_id = roster["students"][0]["student_id"]

    # Assessment 1: Quiz out of 25 (scored 15 -> 60%)
    e1 = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Quiz 1",
            "subject": "MATH201",
            "max_marks": 25.0,
            "exam_date": "2026-10-10",
            "start_time": "09:00",
            "end_time": "10:00",
            "publish": True,
        },
    )).json()
    await client.post(
        f"/api/v1/exams/{e1['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 15.0}], "publish_now": True},
    )

    # Assessment 2: Midterm out of 100 (scored 75 -> 75%)
    e2 = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Midterm",
            "subject": "MATH201",
            "max_marks": 100.0,
            "exam_date": "2026-11-01",
            "start_time": "10:00",
            "end_time": "12:00",
            "publish": True,
        },
    )).json()
    await client.post(
        f"/api/v1/exams/{e2['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 75.0}], "publish_now": True},
    )

    # Assessment 3: Final out of 50 (scored 45 -> 90%)
    e3 = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Final Project",
            "subject": "MATH201",
            "max_marks": 50.0,
            "exam_date": "2026-12-05",
            "start_time": "14:00",
            "end_time": "16:00",
            "publish": True,
        },
    )).json()
    await client.post(
        f"/api/v1/exams/{e3['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 45.0}], "publish_now": True},
    )

    # Student retrieves history & performance summary
    hist_res = await client.get("/api/v1/marks/history", headers=s["headers"])
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert hist["total_assessments"] == 3

    math_subj = next(sub for sub in hist["subjects"] if sub["subject"] == "MATH201")
    assert math_subj["sample_count"] == 3
    # Normalized percentages: 60%, 75%, 90%
    # Average: (60 + 75 + 90) / 3 = 75.0%
    assert float(math_subj["average_percentage"]) == 75.0
    assert float(math_subj["highest_percentage"]) == 90.0
    assert float(math_subj["lowest_percentage"]) == 60.0
    # Overall improvement: 90 - 60 = +30.0%
    assert float(math_subj["overall_improvement"]) == 30.0

    # Trend points verify chronological steps
    trend = math_subj["trend_points"]
    assert len(trend) == 3
    assert float(trend[0]["normalized_percentage"]) == 60.0
    assert trend[0]["change_from_previous"] is None
    assert float(trend[1]["normalized_percentage"]) == 75.0
    assert float(trend[1]["change_from_previous"]) == 15.0
    assert float(trend[2]["normalized_percentage"]) == 90.0
    assert float(trend[2]["change_from_previous"]) == 15.0


# ── 5. Assignments Lifecycle, Submissions, Personal Tasks & Counts ──────────

async def test_assignments_lifecycle_and_personal_completion(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Shannon", "shannon@college.example.com")
    s = await _auth_student(client, "Claude Shannon Jr", "claudes@student.example.com")
    s_other = await _auth_student(client, "Other Student", "other@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Information Theory", "subject": "IT401"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # 1. Non-member cannot access class assignments
    non_mem = await client.get(f"/api/v1/assignments?class_group_id={c}", headers=s_other["headers"])
    assert non_mem.status_code == 200
    assert len(non_mem.json()) == 0

    # 2. Teacher creates published assignment with attachment metadata
    assign_res = await client.post(
        "/api/v1/assignments",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "title": "Problem Set 1: Entropy & Compression",
            "description": "Solve exercises 1 through 5 on page 42",
            "due_date": "2026-11-30",
            "due_time": "23:59",
            "max_marks": 20.0,
            "attachment_title": "PS1_Handout.pdf",
            "attachment_url": "https://cdn.college.example.com/handouts/ps1.pdf",
            "publish": True,
        },
    )
    assert assign_res.status_code == 201
    assign = assign_res.json()
    assign_id = assign["id"]
    assert assign["status"] == "published"
    assert assign["attachment_title"] == "PS1_Handout.pdf"

    # 3. Student views assignment in upcoming list
    up_res = await client.get("/api/v1/assignments/upcoming", headers=s["headers"])
    assert up_res.status_code == 200
    assert len(up_res.json()) >= 1

    # 4. Student marks assignment as completed for personal tracking
    comp_res = await client.post(
        f"/api/v1/assignments/{assign_id}/complete",
        headers=s["headers"],
        json={"is_completed": True},
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["is_completed"] is True

    # 5. Student submits formal response
    sub_res = await client.post(
        f"/api/v1/assignments/{assign_id}/submit",
        headers=s["headers"],
        json={
            "submission_content": "Detailed proofs and Python script implementation",
            "attachment_url": "https://storage.example.com/submissions/shannon_ps1.py",
        },
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "submitted"

    # 6. Teacher grades the submission
    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    student_id = roster["students"][0]["student_id"]

    grade_res = await client.post(
        f"/api/v1/assignments/{assign_id}/submissions/{student_id}/grade",
        headers=t["headers"],
        json={"marks_obtained": 19.5, "feedback": "Excellent proof of Huffman optimality"},
    )
    assert grade_res.status_code == 200
    assert float(grade_res.json()["marks_obtained"]) == 19.5

    # 7. Dashboard counts
    counts_t = await client.get("/api/v1/assignments/counts", headers=t["headers"])
    assert counts_t.status_code == 200
    assert counts_t.json()["total_active"] >= 1

    counts_s = await client.get("/api/v1/assignments/counts", headers=s["headers"])
    assert counts_s.status_code == 200
    assert counts_s.json()["submitted_count"] >= 1


# ── 6. Permissions, Negative Cases & Role Boundary Enforcement ───────────────

async def test_academic_permissions_and_role_boundaries(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Auth", "prof.auth@college.example.com")
    t_other = await _auth_teacher(client, "Prof Other", "prof.other@college.example.com")
    s = await _auth_student(client, "Student Perm", "student.perm@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Cybersecurity", "subject": "CS502"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # 1. Student CANNOT create exam -> 403
    s_create = await client.post(
        "/api/v1/exams",
        headers=s["headers"],
        json={
            "class_group_id": c,
            "name": "Hacked Exam",
            "max_marks": 100.0,
            "exam_date": "2026-11-28",
            "start_time": "10:00",
            "end_time": "12:00",
        },
    )
    assert s_create.status_code == 403

    # 2. Teacher creates exam
    exam = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Security Audit Exam",
            "max_marks": 100.0,
            "exam_date": "2026-11-28",
            "start_time": "10:00",
            "end_time": "12:00",
        },
    )).json()

    # 3. Unauthorized teacher CANNOT publish or enter marks -> 403
    unauth_pub = await client.post(f"/api/v1/exams/{exam['id']}/publish", headers=t_other["headers"])
    assert unauth_pub.status_code == 403

    unauth_marks = await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t_other["headers"],
        json={"marks": [{"student_id": s["public_id"], "marks_obtained": 50.0}]},
    )
    assert unauth_marks.status_code == 403


# ── 7. Conflict with Class Timetable Slot ────────────────────────────────────

async def test_exam_conflict_with_timetable_slot(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Slot", "prof.slot@college.example.com")
    s = await _auth_student(client, "Student Timetable", "student.tt@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Database Systems", "subject": "CS303"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    # Create a regular timetable slot on Friday (period 1: 09:00 to 09:50)
    slot_res = await client.post(
        f"/api/v1/timetable/classes/{c}/slots",
        headers=t["headers"],
        json={
            "day_of_week": "friday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "09:50",
            "room": "Lab 3",
        },
    )
    assert slot_res.status_code == 201

    # 2026-11-27 is a Friday. Propose exam from 09:30 to 11:00 (overlaps with 09:00-09:50)
    conflict_res = await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Friday Surprise Test",
            "max_marks": 20.0,
            "exam_date": "2026-11-27",
            "start_time": "09:30",
            "end_time": "11:00",
        },
    )
    assert conflict_res.status_code == 409
    err = conflict_res.json()
    assert "error" in err or "message" in err

    # Conflict check endpoint specifically reports class_overlap
    chk = (await client.post(
        f"/api/v1/exams/check-conflicts?class_group_id={c}&exam_date=2026-11-27&start_time=09:30&end_time=11:00",
        headers=t["headers"],
    )).json()
    assert chk["has_conflicts"] is True
    assert any(item["conflict_type"] == "class_overlap" for item in chk["conflicts"])


# ── 8. Retention Policy: Records Preserved When Student Leaves Class ──────────

async def test_retention_policy_marks_preserved_after_student_leaves(client: AsyncClient):
    t = await _auth_teacher(client, "Prof Retention", "prof.retention@college.example.com")
    s = await _auth_student(client, "Student Leaving", "student.leaving@student.example.com")

    c = (await client.post(
        "/api/v1/classes", headers=t["headers"], json={"name": "Distributed Systems", "subject": "CS404"}
    )).json()["id"]
    await _enroll_student(client, t, s, c)

    roster = (await client.get(f"/api/v1/attendance/classes/{c}/roster", headers=t["headers"])).json()
    student_id = roster["students"][0]["student_id"]

    # Teacher creates and publishes exam and enters marks
    exam = (await client.post(
        "/api/v1/exams",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "name": "Distributed Midterm",
            "max_marks": 50.0,
            "exam_date": "2026-11-15",
            "start_time": "10:00",
            "end_time": "12:00",
            "publish": True,
        },
    )).json()

    await client.post(
        f"/api/v1/exams/{exam['id']}/marks",
        headers=t["headers"],
        json={"marks": [{"student_id": student_id, "marks_obtained": 44.0}], "publish_now": True},
    )

    # Teacher creates published assignment
    assign = (await client.post(
        "/api/v1/assignments",
        headers=t["headers"],
        json={
            "class_group_id": c,
            "title": "Raft Consensus Lab",
            "due_date": "2026-11-20",
            "publish": True,
        },
    )).json()

    # Student formally submits
    await client.post(
        f"/api/v1/assignments/{assign['id']}/submit",
        headers=s["headers"],
        json={"submission_content": "https://github.com/student/raft"},
    )

    # Student leaves the class
    leave_class = await client.post(f"/api/v1/classes/{c}/leave", headers=s["headers"])
    assert leave_class.status_code == 200

    # Verification: Teacher still has the exam mark and submission records intact!
    marks = (await client.get(f"/api/v1/exams/{exam['id']}/marks", headers=t["headers"])).json()
    assert len(marks) == 1
    assert float(marks[0]["marks_obtained"]) == 44.0

    # History endpoint still includes the student's earned marks
    history = (await client.get(f"/api/v1/marks/history?student_id={student_id}", headers=t["headers"])).json()
    assert history["total_assessments"] >= 1
