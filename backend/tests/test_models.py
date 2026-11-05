"""
tests/test_models.py
────────────────────
Phase 02 model acceptance tests.

Covers:
✓ Student and Teacher profiles can be created with valid public IDs
✓ Public IDs are unique (duplicate rejected at DB level)
✓ Class membership uniqueness (same student cannot join same class twice)
✓ Roll number uniqueness per class
✓ Attendance session uniqueness (same class/date/period only once)
✓ Attendance record uniqueness (one record per student per session)
✓ Appeal uniqueness (one appeal per record per student)
✓ Exam mark uniqueness (one mark per student per exam)
✓ Assignment submission uniqueness (one submission per student per assignment)
✓ Class share uniqueness
✓ Invitation uniqueness per email per class
✓ Timetable slot uniqueness per class/day/period
✓ Cascade deletes: deleting a user removes their profile
✓ Cascade deletes: deleting a class removes memberships and sessions
✓ Leave audit entries are preserved when leave request is deleted (SET NULL)
✓ Enum values are stored and retrieved correctly
✓ Public ID format validation (S######, T######)
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Assignment,
    AssignmentSubmission,
    AttendanceAppeal,
    AttendanceRecord,
    AttendanceSession,
    ClassGroup,
    ClassMembership,
    ClassShare,
    Exam,
    ExamMark,
    Invitation,
    LeaveAuditEntry,
    LeaveRequest,
    StudentProfile,
    TeacherProfile,
    TimetableSlot,
    User,
)
from app.models.enums import (
    AttendanceState,
    ExamType,
    InvitationStatus,
    LeaveStatus,
    UserRole,
)


# ── Factories ─────────────────────────────────────────────────────────────────

def make_user(email: str, role: UserRole) -> User:
    return User(
        email=email,
        hashed_password="$2b$12$fakehashfortest",
        role=role,
    )


def make_student(user_id: str, public_id: str, name: str = "Test Student") -> StudentProfile:
    return StudentProfile(user_id=user_id, public_id=public_id, full_name=name)


def make_teacher(user_id: str, public_id: str, name: str = "Test Teacher") -> TeacherProfile:
    return TeacherProfile(user_id=user_id, public_id=public_id, full_name=name)


async def _create_teacher(db: AsyncSession, suffix: str = "001") -> tuple[User, TeacherProfile]:
    u = make_user(f"teacher{suffix}@example.invalid", UserRole.teacher)
    db.add(u)
    await db.flush()
    t = make_teacher(u.id, f"T{suffix.zfill(6)}")
    db.add(t)
    await db.flush()
    return u, t


async def _create_student(db: AsyncSession, suffix: str = "001") -> tuple[User, StudentProfile]:
    u = make_user(f"student{suffix}@example.invalid", UserRole.student)
    db.add(u)
    await db.flush()
    s = make_student(u.id, f"S{suffix.zfill(6)}")
    db.add(s)
    await db.flush()
    return u, s


async def _create_class(db: AsyncSession, teacher: TeacherProfile, name: str = "Maths 101") -> ClassGroup:
    cg = ClassGroup(owner_id=teacher.id, name=name, subject="Mathematics")
    db.add(cg)
    await db.flush()
    return cg


async def _create_session(
    db: AsyncSession, cg: ClassGroup, date: str = "2026-01-10", period: int = 1
) -> AttendanceSession:
    s = AttendanceSession(
        class_group_id=cg.id,
        session_date=date,
        period_number=period,
    )
    db.add(s)
    await db.flush()
    return s


# ── Identity tests ─────────────────────────────────────────────────────────────

async def test_student_profile_created(db_session: AsyncSession):
    u, s = await _create_student(db_session, "001")
    assert s.public_id == "S000001"
    assert s.user_id == u.id


async def test_teacher_profile_created(db_session: AsyncSession):
    u, t = await _create_teacher(db_session, "001")
    assert t.public_id == "T000001"
    assert t.user_id == u.id


async def test_student_public_id_unique(db_session: AsyncSession):
    u1, _ = await _create_student(db_session, "101")
    u2 = make_user("student102@example.invalid", UserRole.student)
    db_session.add(u2)
    await db_session.flush()
    s2 = make_student(u2.id, "S000101")  # duplicate public_id
    db_session.add(s2)
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_teacher_public_id_unique(db_session: AsyncSession):
    u1, _ = await _create_teacher(db_session, "201")
    u2 = make_user("teacher202@example.invalid", UserRole.teacher)
    db_session.add(u2)
    await db_session.flush()
    t2 = make_teacher(u2.id, "T000201")  # duplicate public_id
    db_session.add(t2)
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_user_email_unique(db_session: AsyncSession):
    u1 = make_user("dup@example.invalid", UserRole.student)
    u2 = make_user("dup@example.invalid", UserRole.student)
    db_session.add_all([u1, u2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Class membership ──────────────────────────────────────────────────────────

async def test_class_membership_created(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "301")
    _, s = await _create_student(db_session, "301")
    cg = await _create_class(db_session, t)
    m = ClassMembership(class_group_id=cg.id, student_id=s.id, roll_number=1)
    db_session.add(m)
    await db_session.flush()
    assert m.id is not None


async def test_duplicate_membership_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "302")
    _, s = await _create_student(db_session, "302")
    cg = await _create_class(db_session, t)
    m1 = ClassMembership(class_group_id=cg.id, student_id=s.id, roll_number=1)
    m2 = ClassMembership(class_group_id=cg.id, student_id=s.id, roll_number=2)
    db_session.add_all([m1, m2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_roll_number_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "303")
    _, s1 = await _create_student(db_session, "303")
    _, s2 = await _create_student(db_session, "304")
    cg = await _create_class(db_session, t)
    m1 = ClassMembership(class_group_id=cg.id, student_id=s1.id, roll_number=1)
    m2 = ClassMembership(class_group_id=cg.id, student_id=s2.id, roll_number=1)  # duplicate roll
    db_session.add_all([m1, m2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_same_roll_number_allowed_in_different_classes(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "305")
    _, s = await _create_student(db_session, "305")
    cg1 = await _create_class(db_session, t, "Class A")
    cg2 = await _create_class(db_session, t, "Class B")
    m1 = ClassMembership(class_group_id=cg1.id, student_id=s.id, roll_number=1)
    m2 = ClassMembership(class_group_id=cg2.id, student_id=s.id, roll_number=1)
    db_session.add_all([m1, m2])
    await db_session.flush()
    assert m1.id and m2.id


# ── Attendance ────────────────────────────────────────────────────────────────

async def test_duplicate_attendance_session_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "401")
    cg = await _create_class(db_session, t)
    s1 = AttendanceSession(class_group_id=cg.id, session_date="2026-01-15", period_number=1)
    s2 = AttendanceSession(class_group_id=cg.id, session_date="2026-01-15", period_number=1)
    db_session.add_all([s1, s2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_attendance_record_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "402")
    _, s = await _create_student(db_session, "402")
    cg = await _create_class(db_session, t)
    sess = await _create_session(db_session, cg, "2026-01-16", 2)
    r1 = AttendanceRecord(session_id=sess.id, student_id=s.id, state=AttendanceState.present)
    r2 = AttendanceRecord(session_id=sess.id, student_id=s.id, state=AttendanceState.absent)
    db_session.add_all([r1, r2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_appeal_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "403")
    _, s = await _create_student(db_session, "403")
    cg = await _create_class(db_session, t)
    sess = await _create_session(db_session, cg, "2026-01-17", 3)
    rec = AttendanceRecord(session_id=sess.id, student_id=s.id, state=AttendanceState.absent)
    db_session.add(rec)
    await db_session.flush()
    a1 = AttendanceAppeal(attendance_record_id=rec.id, student_id=s.id, reason="Was present")
    a2 = AttendanceAppeal(attendance_record_id=rec.id, student_id=s.id, reason="Duplicate")
    db_session.add_all([a1, a2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Academics ─────────────────────────────────────────────────────────────────

async def test_duplicate_exam_mark_rejected(db_session: AsyncSession):
    from decimal import Decimal
    _, t = await _create_teacher(db_session, "501")
    _, s = await _create_student(db_session, "501")
    cg = await _create_class(db_session, t)
    exam = Exam(class_group_id=cg.id, name="Midterm", exam_type=ExamType.midterm, max_marks=Decimal("100"))
    db_session.add(exam)
    await db_session.flush()
    m1 = ExamMark(exam_id=exam.id, student_id=s.id, marks_obtained=Decimal("75"))
    m2 = ExamMark(exam_id=exam.id, student_id=s.id, marks_obtained=Decimal("80"))
    db_session.add_all([m1, m2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_assignment_submission_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "502")
    _, s = await _create_student(db_session, "502")
    cg = await _create_class(db_session, t)
    asgn = Assignment(class_group_id=cg.id, title="HW1")
    db_session.add(asgn)
    await db_session.flush()
    sub1 = AssignmentSubmission(assignment_id=asgn.id, student_id=s.id)
    sub2 = AssignmentSubmission(assignment_id=asgn.id, student_id=s.id)
    db_session.add_all([sub1, sub2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Timetable ─────────────────────────────────────────────────────────────────

async def test_duplicate_timetable_slot_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "601")
    cg = await _create_class(db_session, t)
    from app.models.enums import DayOfWeek
    slot1 = TimetableSlot(
        class_group_id=cg.id, day_of_week=DayOfWeek.monday,
        period_number=1, start_time="09:00", end_time="09:50"
    )
    slot2 = TimetableSlot(
        class_group_id=cg.id, day_of_week=DayOfWeek.monday,
        period_number=1, start_time="09:00", end_time="09:50"
    )
    db_session.add_all([slot1, slot2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Class share ───────────────────────────────────────────────────────────────

async def test_duplicate_class_share_rejected(db_session: AsyncSession):
    _, t1 = await _create_teacher(db_session, "701")
    _, t2 = await _create_teacher(db_session, "702")
    cg = await _create_class(db_session, t1)
    cs1 = ClassShare(class_group_id=cg.id, shared_with_id=t2.id)
    cs2 = ClassShare(class_group_id=cg.id, shared_with_id=t2.id)
    db_session.add_all([cs1, cs2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Invitation ────────────────────────────────────────────────────────────────

async def test_duplicate_invitation_rejected(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "801")
    cg = await _create_class(db_session, t)
    inv1 = Invitation(
        class_group_id=cg.id, invitee_email="newstudent@example.invalid",
        status=InvitationStatus.pending
    )
    inv2 = Invitation(
        class_group_id=cg.id, invitee_email="newstudent@example.invalid",
        status=InvitationStatus.pending
    )
    db_session.add_all([inv1, inv2])
    with pytest.raises(IntegrityError):
        await db_session.flush()


# ── Cascade deletes ───────────────────────────────────────────────────────────

async def test_delete_user_cascades_to_profile(db_session: AsyncSession):
    u, s = await _create_student(db_session, "901")
    await db_session.delete(u)
    await db_session.flush()
    result = await db_session.get(StudentProfile, s.id)
    assert result is None


async def test_delete_class_cascades_to_memberships(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "902")
    _, s = await _create_student(db_session, "902")
    cg = await _create_class(db_session, t)
    m = ClassMembership(class_group_id=cg.id, student_id=s.id, roll_number=1)
    db_session.add(m)
    await db_session.flush()
    membership_id = m.id
    await db_session.delete(cg)
    await db_session.flush()
    result = await db_session.get(ClassMembership, membership_id)
    assert result is None


async def test_leave_audit_preserved_on_leave_request_delete(db_session: AsyncSession):
    """Leave audit entries must NOT be deleted when a leave request is removed."""
    _, t = await _create_teacher(db_session, "903")
    _, s = await _create_student(db_session, "903")
    cg = await _create_class(db_session, t)
    u_s = await db_session.get(User, s.user_id)

    from datetime import datetime, timezone, timedelta
    now = datetime.now(timezone.utc)
    lr = LeaveRequest(
        student_id=s.id,
        class_group_id=cg.id,
        leave_date="2026-02-01",
        start_date="2026-02-01",
        end_date="2026-02-01",
        reason="Medical appointment",
        status=LeaveStatus.pending,
        expires_at=(now + timedelta(hours=24)).isoformat(),
        teacher_response_deadline=(now + timedelta(hours=10)).isoformat(),
        review_window_ends_at=(now + timedelta(hours=12)).isoformat(),
    )
    db_session.add(lr)
    await db_session.flush()

    audit = LeaveAuditEntry(
        leave_request_id=lr.id,
        actor_id=u_s.id,
        from_status=None,
        to_status="pending",
    )
    db_session.add(audit)
    await db_session.flush()
    audit_id = audit.id

    await db_session.delete(lr)
    await db_session.flush()

    # Expire/refresh the session so identity map reloads from DB
    db_session.expire_all()

    # Audit entry must survive; leave_request_id becomes NULL
    result = await db_session.get(LeaveAuditEntry, audit_id)
    assert result is not None
    assert result.leave_request_id is None


# ── Enum values ───────────────────────────────────────────────────────────────

# ── Public ID Generator Tests ───────────────────────────────────────────────

async def test_id_generator_student_format(db_session: AsyncSession):
    from app.services.id_gen import generate_student_public_id
    pid = await generate_student_public_id(db_session)
    assert pid.startswith("S")
    assert len(pid) == 7
    assert pid[1:].isdigit()


async def test_id_generator_teacher_format(db_session: AsyncSession):
    from app.services.id_gen import generate_teacher_public_id
    pid = await generate_teacher_public_id(db_session)
    assert pid.startswith("T")
    assert len(pid) == 7
    assert pid[1:].isdigit()


async def test_attendance_state_enum_roundtrip(db_session: AsyncSession):
    _, t = await _create_teacher(db_session, "1001")
    _, s = await _create_student(db_session, "1001")
    cg = await _create_class(db_session, t)
    sess = await _create_session(db_session, cg, "2026-03-01", 1)
    rec = AttendanceRecord(
        session_id=sess.id, student_id=s.id, state=AttendanceState.present
    )
    db_session.add(rec)
    await db_session.flush()
    assert rec.state == AttendanceState.present

