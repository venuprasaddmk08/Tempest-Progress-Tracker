"""
app/routers/dashboard.py
────────────────────────
API routes for teacher and student dashboard summaries, read-optimized role-specific dashboards,
and next-7-day agendas. Derived strictly from canonical records, not mutable counters.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.analytics import (
    StudentDashboardResponse,
    TeacherDashboardResponse,
)
from app.schemas.productivity import (
    DashboardAgendaResponse,
    DashboardTaskSummaryResponse,
)
from app.services.analytics import AnalyticsService
from app.services.productivity import ProductivityService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardTaskSummaryResponse)
async def get_dashboard_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve read-only aggregate dashboard summary.
    Includes pending/completed to-dos, daily goals, pending assignments,
    or assignments awaiting teacher grading, derived from canonical tables.
    """
    service = ProductivityService(db)
    return await service.get_dashboard_summary(user)


@router.get("/agenda", response_model=DashboardAgendaResponse)
async def get_dashboard_agenda(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve the next-7-day academic and timetable agenda.
    Combines scheduled recurring timetable slots, scheduled exams,
    and upcoming assignment due dates for enrolled students or teaching staff.
    """
    service = ProductivityService(db)
    return await service.get_dashboard_agenda(user)


@router.get("/student", response_model=StudentDashboardResponse, status_code=status.HTTP_200_OK)
async def get_student_dashboard(
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Read-optimized dashboard for students.
    Returns date context, class membership state, overall and subject-wise attendance,
    warnings, streak, monthly calendar, next-7-days agenda, upcoming exams,
    pending assignments, announcements, unread notifications, and daily goal progress.
    """
    service = AnalyticsService(db)
    return await service.get_student_dashboard(user.student_profile, user)


@router.get("/teacher", response_model=TeacherDashboardResponse, status_code=status.HTTP_200_OK)
async def get_teacher_dashboard(
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Read-optimized dashboard for teachers.
    Returns next-7-days agenda, pending leave requests count, assignments pending grading,
    and class-by-class performance summaries including attendance averages,
    students below 80% threshold, and recent attendance trends.
    """
    service = AnalyticsService(db)
    return await service.get_teacher_dashboard(user.teacher_profile, user)
