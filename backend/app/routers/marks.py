"""
app/routers/marks.py
────────────────────
API routes for marks correction, audit trail history, and student performance trends.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.academics import (
    ExamMarkAuditResponse,
    ExamMarkCorrectionRequest,
    ExamMarkResponse,
    StudentExamHistoryResponse,
)
from app.services.academics import AcademicService

router = APIRouter(prefix="/marks", tags=["Marks & Academic Records"])


@router.patch("/{mark_id}", response_model=ExamMarkResponse)
async def correct_mark(
    mark_id: str,
    req: ExamMarkCorrectionRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Correct a student's marks.
    If the marks are already published, an explicit reason is strictly mandatory.
    All changes append to the immutable audit trail.
    """
    service = AcademicService(db)
    return await service.correct_mark(user.teacher_profile, user, mark_id, req)


@router.get("/{mark_id}/audits", response_model=List[ExamMarkAuditResponse])
async def get_mark_audits(
    mark_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    View complete chronological audit trail of marks changes, authors, and reasons.
    """
    service = AcademicService(db)
    return await service.get_mark_audits(mark_id, user)


@router.get("/history", response_model=StudentExamHistoryResponse)
async def get_student_exam_history(
    student_id: Optional[str] = Query(None, description="Optional student ID for teachers viewing a student"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Provide student exam history grouped by subject and exam name.
    Calculates subject-wise improvement over time using comparable assessments normalized to percentage.
    Returns average marks, highest score, lowest score, and trend points with sample counts.
    """
    service = AcademicService(db)
    target_student_id = student_id if (student_id and user.role == "teacher") else user.student_profile.id
    return await service.get_student_exam_history(target_student_id, user)

