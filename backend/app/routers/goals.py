"""
app/routers/goals.py
────────────────────
API routes for student daily goal management.
Scoped strictly to the authenticated student profile.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import require_student
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.productivity import (
    DailyGoalCreateRequest,
    DailyGoalResponse,
    DailyGoalUpdateRequest,
)
from app.services.productivity import ProductivityService

router = APIRouter(prefix="/goals", tags=["Daily Goals"])


@router.post("", response_model=DailyGoalResponse, status_code=status.HTTP_201_CREATED)
async def create_daily_goal(
    req: DailyGoalCreateRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Create a new daily goal for the authenticated student."""
    service = ProductivityService(db)
    return await service.create_daily_goal(user.student_profile, req)


@router.get("", response_model=List[DailyGoalResponse])
async def list_daily_goals(
    date: Optional[str] = Query(None, description="Filter by YYYY-MM-DD"),
    is_completed: Optional[bool] = Query(None, description="Filter by completion status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """List daily goals for the authenticated student."""
    service = ProductivityService(db)
    return await service.list_daily_goals(
        user.student_profile,
        date=date,
        is_completed=is_completed,
        limit=limit,
        offset=offset,
    )


@router.patch("/{goal_id}", response_model=DailyGoalResponse)
async def update_daily_goal(
    goal_id: str,
    req: DailyGoalUpdateRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Update a daily goal owned by the authenticated student."""
    service = ProductivityService(db)
    return await service.update_daily_goal(user.student_profile, goal_id, req)


@router.post("/{goal_id}/complete", response_model=DailyGoalResponse)
async def complete_daily_goal(
    goal_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Mark a daily goal as completed."""
    service = ProductivityService(db)
    return await service.complete_daily_goal(user.student_profile, goal_id)


@router.post("/{goal_id}/reopen", response_model=DailyGoalResponse)
async def reopen_daily_goal(
    goal_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Reopen a completed daily goal."""
    service = ProductivityService(db)
    return await service.reopen_daily_goal(user.student_profile, goal_id)


@router.delete("/{goal_id}")
async def delete_daily_goal(
    goal_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Delete a daily goal owned by the authenticated student."""
    service = ProductivityService(db)
    return await service.delete_daily_goal(user.student_profile, goal_id)
