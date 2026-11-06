"""
app/routers/assignments.py
──────────────────────────
API routes for assignment creation, publishing, personal task completion,
formal submissions, teacher grading, and dashboard counts.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.academics import (
    AssignmentCountsResponse,
    AssignmentCreateRequest,
    AssignmentGradeRequest,
    AssignmentPersonalCompleteRequest,
    AssignmentResponse,
    AssignmentSubmissionRequest,
    AssignmentSubmissionResponse,
    AssignmentUpdateRequest,
)
from app.services.academics import AcademicService

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.post("", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
async def create_assignment(
    req: AssignmentCreateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new assignment for a class.
    Optionally publish immediately, initializing pending submissions for all enrolled students.
    """
    service = AcademicService(db)
    return await service.create_assignment(user.teacher_profile, user, req)


@router.get("/counts", response_model=AssignmentCountsResponse)
async def get_assignment_counts(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Provide teacher class-level counts or student dashboard counts for pending, submitted, and overdue assignments.
    """
    service = AcademicService(db)
    return await service.get_assignment_counts(user)


@router.get("/upcoming", response_model=List[AssignmentResponse])
async def get_upcoming_assignments(
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Provide student dashboard list for upcoming and pending assignments.
    """
    service = AcademicService(db)
    return await service.get_upcoming_assignments(user)


@router.get("", response_model=List[AssignmentResponse])
async def list_assignments(
    class_group_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    subject: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List assignments with filters for class, subject, and status.
    Students see only published assignments for their enrolled classes.
    """
    service = AcademicService(db)
    return await service.list_assignments(
        user=user,
        class_group_id=class_group_id,
        status_filter=status_filter,
        subject=subject,
        limit=limit,
        offset=offset,
    )


@router.patch("/{assignment_id}", response_model=AssignmentResponse)
async def update_assignment(
    assignment_id: str,
    req: AssignmentUpdateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Update assignment details, due date/time, and max marks."""
    service = AcademicService(db)
    return await service.update_assignment(user.teacher_profile, user, assignment_id, req)


@router.post("/{assignment_id}/publish", response_model=AssignmentResponse)
async def publish_assignment(
    assignment_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Publish assignment and notify enrolled students."""
    service = AcademicService(db)
    return await service.publish_assignment(user.teacher_profile, user, assignment_id)


@router.post("/{assignment_id}/close", response_model=AssignmentResponse)
async def close_assignment(
    assignment_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Close assignment to prevent further submissions."""
    service = AcademicService(db)
    return await service.close_assignment(user.teacher_profile, user, assignment_id)


@router.post("/{assignment_id}/submit", response_model=AssignmentSubmissionResponse)
async def submit_assignment(
    assignment_id: str,
    req: AssignmentSubmissionRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Formal assignment submission by an enrolled student.
    Marks status as submitted (or late_submitted if past due date).
    """
    service = AcademicService(db)
    return await service.submit_assignment(user.student_profile, user, assignment_id, req)


@router.post("/{assignment_id}/complete", response_model=AssignmentSubmissionResponse)
async def toggle_personal_completion(
    assignment_id: str,
    req: AssignmentPersonalCompleteRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Allow a student to toggle an assignment as a personally completed task.
    Distinguished from formal submission.
    """
    service = AcademicService(db)
    return await service.toggle_personal_completion(user.student_profile, user, assignment_id, req)


@router.post(
    "/{assignment_id}/submissions/{student_id}/grade",
    response_model=AssignmentSubmissionResponse,
)
async def grade_submission(
    assignment_id: str,
    student_id: str,
    req: AssignmentGradeRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Teacher evaluates and awards marks/feedback for a student assignment submission.
    """
    service = AcademicService(db)
    return await service.grade_submission(user.teacher_profile, user, assignment_id, student_id, req)

