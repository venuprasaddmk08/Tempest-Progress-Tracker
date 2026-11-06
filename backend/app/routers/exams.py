"""
app/routers/exams.py
────────────────────
API routes for examinations, timetable scheduling, conflict checks,
publishing, cancellation, and marks grading.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.academics import (
    BulkExamMarksRequest,
    ExamConflictCheckResponse,
    ExamCreateRequest,
    ExamMarkResponse,
    ExamResponse,
    ExamUpdateRequest,
)
from app.services.academics import AcademicService

router = APIRouter(prefix="/exams", tags=["Examinations"])


@router.post("", response_model=ExamResponse, status_code=status.HTTP_201_CREATED)
async def create_exam(
    req: ExamCreateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new teacher-defined examination.
    Detects timetable and exam schedule conflicts for enrolled students.
    """
    service = AcademicService(db)
    return await service.create_exam(user.teacher_profile, user, req)


@router.post("/check-conflicts", response_model=ExamConflictCheckResponse)
async def check_exam_conflicts(
    class_group_id: str = Query(...),
    exam_date: str = Query(..., description="YYYY-MM-DD"),
    start_time: str = Query(..., description="HH:MM"),
    end_time: str = Query(..., description="HH:MM"),
    exclude_exam_id: Optional[str] = Query(None),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Dedicated check for exam conflicts against student class timetables and other exams.
    """
    service = AcademicService(db)
    conflicts = await service.check_exam_conflicts(
        class_group_id=class_group_id,
        exam_date=exam_date,
        start_time=start_time,
        end_time=end_time,
        exclude_exam_id=exclude_exam_id,
    )
    return ExamConflictCheckResponse(
        has_conflicts=len(conflicts) > 0,
        conflict_count=len(conflicts),
        conflicts=conflicts,
    )


@router.get("/upcoming", response_model=List[ExamResponse])
async def get_upcoming_exams(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Expose upcoming published examinations for student dashboard and reminders.
    """
    service = AcademicService(db)
    return await service.get_upcoming_exams(user)


@router.get("", response_model=List[ExamResponse])
async def list_exams(
    class_group_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    subject: Optional[str] = Query(None),
    academic_term: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List examinations with filtering and pagination.
    Teachers see drafts/published for their classes; students see only published/cancelled.
    """
    service = AcademicService(db)
    return await service.list_exams(
        user=user,
        class_group_id=class_group_id,
        status_filter=status_filter,
        subject=subject,
        academic_term=academic_term,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )


@router.get("/{exam_id}", response_model=ExamResponse)
async def get_exam(
    exam_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get exam details with candidate and marks counts."""
    service = AcademicService(db)
    return await service.get_exam_detail(exam_id, user)


@router.patch("/{exam_id}", response_model=ExamResponse)
async def update_exam(
    exam_id: str,
    req: ExamUpdateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Update exam details, dates, times, and venue."""
    service = AcademicService(db)
    return await service.update_exam(user.teacher_profile, user, exam_id, req)


@router.post("/{exam_id}/publish", response_model=ExamResponse)
async def publish_exam(
    exam_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Publish exam timetable entry and notify enrolled students."""
    service = AcademicService(db)
    return await service.publish_exam(user.teacher_profile, user, exam_id)


@router.post("/{exam_id}/cancel", response_model=ExamResponse)
async def cancel_exam(
    exam_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Cancel exam and notify enrolled students."""
    service = AcademicService(db)
    return await service.cancel_exam(user.teacher_profile, user, exam_id)


# ── Exam Marks Endpoints ─────────────────────────────────────────────────────

@router.post("/{exam_id}/marks", response_model=List[ExamMarkResponse])
async def enter_exam_marks(
    exam_id: str,
    req: BulkExamMarksRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Enter marks for an exam. Can save as draft or publish immediately to students.
    """
    service = AcademicService(db)
    return await service.enter_marks(user.teacher_profile, user, exam_id, req)


@router.get("/{exam_id}/marks", response_model=List[ExamMarkResponse])
async def get_exam_marks(
    exam_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get marks for an exam. Teachers see all candidates; students see only their own published mark.
    """
    service = AcademicService(db)
    return await service.get_exam_marks(exam_id, user)


@router.post("/{exam_id}/marks/publish", response_model=dict)
async def publish_exam_marks(
    exam_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Publish draft marks to students and dispatch notification alerts.
    """
    service = AcademicService(db)
    return await service.publish_exam_marks(user.teacher_profile, user, exam_id)

