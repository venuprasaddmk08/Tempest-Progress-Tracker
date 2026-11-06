"""
app/routers/attendance.py
─────────────────────────
API routes for attendance roster inspection, bulk marking, audited corrections,
subject analytics, 80% threshold warnings, calendar view, absence notices,
and attendance appeals.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.attendance import (
    AbsenceNoticeResponse,
    AppealDecisionRequest,
    AppealResponse,
    AttendanceCorrectionRequest,
    AttendanceRecordResponse,
    AttendanceSessionResponse,
    BulkAttendanceMarkRequest,
    ClassRosterResponse,
    CorrectionAuditItem,
    CreateAppealRequest,
    MonthlyCalendarResponse,
    StudentAttendanceSummaryResponse,
)
from app.services.attendance import AttendanceService

router = APIRouter(prefix="/attendance", tags=["Attendance Management & Engine"])


# ── Roster & Student Selection ───────────────────────────────────────────────

@router.get("/classes/{class_id}/roster", response_model=ClassRosterResponse)
async def get_class_attendance_roster(
    class_id: str,
    search: Optional[str] = Query(None, description="Search by student public ID or name"),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns the active eligible roster for a class group with roll numbers and contact info.
    Supports instant search by student ID or name.
    """
    service = AttendanceService(db)
    cg, roster = await service.get_class_roster(user.teacher_profile, class_id, search=search)
    return ClassRosterResponse(
        class_id=cg.id,
        class_name=cg.name,
        subject=cg.subject,
        total_students=len(roster),
        students=roster,
    )


# ── Bulk Attendance Marking ──────────────────────────────────────────────────

@router.post("/mark", response_model=AttendanceSessionResponse, status_code=status.HTTP_201_CREATED)
async def bulk_mark_attendance(
    req: BulkAttendanceMarkRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Atomically mark attendance for a class session.
    Supports default-present marking with explicit absent overrides.
    Automatically generates end-of-day absence notices for absent students.
    """
    service = AttendanceService(db)
    return await service.bulk_mark_attendance(user.teacher_profile, req)


# ── Record Correction & Auditing ─────────────────────────────────────────────

@router.patch("/records/{record_id}", response_model=AttendanceRecordResponse)
async def correct_attendance_record(
    record_id: str,
    req: AttendanceCorrectionRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Correct an individual attendance record with a required audit reason.
    Maintains an immutable audit trail with previous value, new value, actor, and timestamp.
    """
    service = AttendanceService(db)
    rec, _ = await service.correct_attendance_record(user.teacher_profile, user, record_id, req)
    now_utc = datetime.now(timezone.utc).isoformat()
    return AttendanceRecordResponse(
        id=rec.id,
        session_id=rec.session_id,
        student_id=rec.student_id,
        student_name=rec.student.full_name if rec.student else "",
        student_public_id=rec.student.public_id if rec.student else "",
        roll_number=None,
        state=rec.state.value if hasattr(rec.state, "value") else str(rec.state),
        marked_by_id=rec.marked_by_id,
        marked_by_name=user.teacher_profile.full_name if user.teacher_profile else user.email,
        resolved_by_appeal_id=rec.resolved_by_appeal_id,
        created_at=rec.created_at.isoformat() if rec.created_at else now_utc,
        updated_at=rec.updated_at.isoformat() if rec.updated_at else now_utc,
    )


@router.get("/records/{record_id}/audits", response_model=List[CorrectionAuditItem])
async def get_record_audit_history(
    record_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    View immutable audit trail for corrections on a specific attendance record.
    Accessible to authorised teachers and the record's student.
    """
    service = AttendanceService(db)
    return await service.get_record_audits(
        record_id=record_id,
        current_user=user,
        teacher_profile=user.teacher_profile if user.role == UserRole.teacher else None,
        student_profile=user.student_profile if user.role == UserRole.student else None,
    )


# ── Attendance Summary, Aggregation & 80% Threshold Warnings ─────────────────

@router.post("/calculator", status_code=status.HTTP_200_OK)
async def calculate_attendance_calculator_shortcut(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    *,
    req: dict,
):
    """Alias for /api/v1/analytics/attendance/calculator."""
    from app.schemas.analytics import AttendanceCalculatorRequest
    from app.services.analytics import AnalyticsService

    calc_req = AttendanceCalculatorRequest(**req)
    service = AnalyticsService(db)
    return await service.calculate_attendance_shortage(user.student_profile, calc_req)


@router.get("/summary", response_model=StudentAttendanceSummaryResponse)
async def get_attendance_summary(
    student_id: Optional[str] = Query(None, description="Student profile ID (Teachers only)"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns subject-wise attendance breakdown, weighted aggregate overall percentage,
    persistent below-80% warnings with affected subject counts, and consecutive attendance streak.
    Students can only view their own attendance summary.
    """
    if user.role == UserRole.student:
        target_student_id = user.student_profile.id
    elif user.role == UserRole.teacher:
        if not student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Teachers must provide a 'student_id' parameter to view attendance summary.",
            )
        target_student_id = student_id
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    service = AttendanceService(db)
    return await service.get_student_summary(target_student_id)


# ── Monthly Calendar View ────────────────────────────────────────────────────

@router.get("/calendar", response_model=MonthlyCalendarResponse)
async def get_monthly_attendance_calendar(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    student_id: Optional[str] = Query(None, description="Student profile ID (Teachers only)"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns a monthly attendance calendar grouped by date with semantic status codes
    (green for present, red for absent, blue for approved leave, gray for upcoming).
    Includes scheduled timetable occurrences for current active enrolments.
    """
    if user.role == UserRole.student:
        target_student_id = user.student_profile.id
    elif user.role == UserRole.teacher:
        if not student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Teachers must provide a 'student_id' parameter to view calendar.",
            )
        target_student_id = student_id
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    service = AttendanceService(db)
    return await service.get_monthly_calendar(target_student_id, year, month)


# ── Absence Notices ──────────────────────────────────────────────────────────

@router.get("/notices", response_model=List[AbsenceNoticeResponse])
async def get_student_absence_notices(
    include_expired: bool = Query(False, description="Whether to include expired notices"),
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns active absence notices for the student expiring at the end of the local day.
    """
    service = AttendanceService(db)
    return await service.get_student_notices(user.student_profile.id, include_expired=include_expired)


# ── Attendance Appeals Workflow ──────────────────────────────────────────────

@router.post("/appeals", response_model=AppealResponse, status_code=status.HTTP_201_CREATED)
async def submit_attendance_appeal(
    req: CreateAppealRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Submit an appeal against an unexcused absence record.
    Prevents duplicate active appeals for the same attendance record.
    Notifies the class teacher for review.
    """
    service = AttendanceService(db)
    return await service.create_appeal(
        student=user.student_profile,
        record_id=req.attendance_record_id,
        reason=req.reason,
        note=req.note,
    )


@router.post("/appeals/{appeal_id}/decision", response_model=AppealResponse)
async def decide_attendance_appeal(
    appeal_id: str,
    req: AppealDecisionRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Review an attendance appeal (upheld or dismissed).
    On approval (upheld): automatically corrects the attendance record to present with an audit log.
    On rejection (dismissed): preserves the original attendance record and records teacher justification.
    """
    service = AttendanceService(db)
    return await service.decide_appeal(
        teacher=user.teacher_profile,
        user=user,
        appeal_id=appeal_id,
        decision=req.decision,
        reviewer_note=req.reviewer_note,
    )
