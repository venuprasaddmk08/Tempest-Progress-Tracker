"""
app/routers/leave.py
────────────────────
API routes for student leave requests, teacher decisions,
cancellations, leave boards, lifecycle sweeps, and post-leave absence checks.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.background_jobs.leave_expiry import run_leave_lifecycle_sweep
from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.leave import (
    CreateLeaveRequest,
    LeaveDecisionRequest,
    LeaveRequestResponse,
    PostLeaveCheckResult,
)
from app.services.leave import LeaveService

router = APIRouter(prefix="/leaves", tags=["Leave Requests & Workflow"])


# ── Student Leave Submission & Cancellation ──────────────────────────────────

@router.post("", response_model=LeaveRequestResponse, status_code=status.HTTP_201_CREATED)
async def submit_leave_request(
    req: CreateLeaveRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Submit a leave request for an enrolled class.
    Validates active membership, date range, and prevents overlapping active requests.
    Calculates authoritative 10-hour teacher deadline, 2-hour review window, and 24-hour max lifecycle.
    """
    service = LeaveService(db)
    return await service.submit_leave_request(user.student_profile, user, req)


@router.post("/{leave_id}/cancel", response_model=LeaveRequestResponse)
async def cancel_leave_request(
    leave_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Cancel a pending leave request before the teacher decision deadline.
    """
    service = LeaveService(db)
    return await service.cancel_leave_request(user.student_profile, user, leave_id)


@router.get("/mine", response_model=List[LeaveRequestResponse])
async def list_my_leave_requests(
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by pending, approved, rejected, expired, cancelled, all"),
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    View student's leave requests with authoritative deadline timestamps and immutable audit history.
    """
    service = LeaveService(db)
    return await service.get_student_leaves(user.student_profile.id, status_filter=status_filter)


# ── Teacher Leave Board & Decisions ──────────────────────────────────────────

@router.get("/board", response_model=List[LeaveRequestResponse])
async def get_teacher_leave_board(
    status_filter: Optional[str] = Query(None, alias="status", description="pending, awaiting_review, approved, rejected, all"),
    class_id: Optional[str] = Query(None, description="Optional class ID filter"),
    start_date: Optional[str] = Query(None, description="Filter requests starting on or after YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="Filter requests ending on or before YYYY-MM-DD"),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    View leave request board across all classes owned or shared with the teacher.
    """
    service = LeaveService(db)
    return await service.get_teacher_leave_board(
        teacher=user.teacher_profile,
        status_filter=status_filter,
        class_id=class_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.post("/{leave_id}/decision", response_model=LeaveRequestResponse)
async def decide_leave_request(
    leave_id: str,
    req: LeaveDecisionRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Approve or reject a leave request.
    Permitted within the 10-hour teacher window or during the 2-hour review window.
    Rejection requires a mandatory reason. All state changes are appended to the audit trail.
    """
    service = LeaveService(db)
    return await service.decide_leave_request(user.teacher_profile, user, leave_id, req)


# ── Post-Leave Attendance Check ──────────────────────────────────────────────

@router.post("/{leave_id}/check-attendance", response_model=PostLeaveCheckResult)
async def check_post_leave_attendance(
    leave_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Perform a post-leave attendance inspection for an approved leave request.
    Verifies conducted sessions during leave and alerts if the student was marked absent after returning.
    """
    service = LeaveService(db)
    return await service.check_post_leave_attendance(leave_id)


# ── Lifecycle Sweep Maintenance ──────────────────────────────────────────────

@router.post("/sweep", response_model=dict)
async def trigger_leave_lifecycle_sweep(
    as_of: Optional[str] = Query(
        None,
        description=(
            "ISO-8601 UTC timestamp to use as 'now' for deadline comparisons. "
            "Only honoured when APP_ENV=test. Useful for time-travel in acceptance tests."
        ),
    ),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger the idempotent background lifecycle sweep.
    Reconciles 10-hour response deadlines, 2-hour review windows, and 24-hour expirations.
    """
    from app.core.config import settings

    as_of_time: Optional[datetime] = None
    if as_of and settings.APP_ENV == "test":
        try:
            as_of_time = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
            if as_of_time.tzinfo is None:
                from datetime import timezone as _tz
                as_of_time = as_of_time.replace(tzinfo=_tz.utc)
        except ValueError:
            pass

    return await run_leave_lifecycle_sweep(db, as_of_time=as_of_time)

