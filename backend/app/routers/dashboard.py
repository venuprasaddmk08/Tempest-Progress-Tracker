"""
app/routers/dashboard.py
────────────────────────
API routes for teacher and student dashboard summaries and next-7-day agendas.
Derived strictly from canonical records, not mutable counters.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.productivity import (
    DashboardAgendaResponse,
    DashboardTaskSummaryResponse,
)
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
