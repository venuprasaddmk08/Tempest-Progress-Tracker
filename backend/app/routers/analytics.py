"""
app/routers/analytics.py
────────────────────────
API endpoints for Phase 11:
  - Attendance shortage and scenario projection calculator
  - Class-level performance analytics with date filters and authorization
  - Individual student academic and attendance overview for teachers
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.analytics import (
    AttendanceCalculatorRequest,
    AttendanceCalculatorResponse,
    ClassPerformanceDetailResponse,
    StudentOverviewResponse,
)
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics & Calculator"])


@router.post(
    "/attendance/calculator",
    response_model=AttendanceCalculatorResponse,
    status_code=status.HTTP_200_OK,
)
async def calculate_attendance_shortage(
    req: AttendanceCalculatorRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Simulates attendance scenarios and calculates the minimum consecutive classes
    needed to reach or restore the 80% attendance requirement.
    Uses persisted student attendance counts unless explicit overrides are passed.
    """
    service = AnalyticsService(db)
    student = user.student_profile
    return await service.calculate_attendance_shortage(student, req)


@router.get(
    "/classes/{class_id}",
    response_model=ClassPerformanceDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_class_performance(
    class_id: str,
    start_date: Optional[str] = Query(None, description="Optional start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Optional end date (YYYY-MM-DD)"),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Detailed class performance analytics including attendance average,
    students below 80% threshold, and trend points over time.
    Restricted to teachers who own or have shared access to the class.
    """
    service = AnalyticsService(db)
    return await service.get_class_performance_detail(
        teacher=user.teacher_profile,
        class_id=class_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/students/{student_id}",
    response_model=StudentOverviewResponse,
    status_code=status.HTTP_200_OK,
)
async def get_student_overview(
    student_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Detailed overview of an individual student's attendance, marks, and assignments.
    Restricted to teachers who teach the student in at least one class.
    """
    service = AnalyticsService(db)
    return await service.get_student_overview_for_teacher(
        teacher=user.teacher_profile,
        student_id=student_id,
    )

