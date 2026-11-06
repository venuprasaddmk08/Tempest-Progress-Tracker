"""
app/routers/timer.py
────────────────────
API routes for the study / focus timer and timer preferences.
Calculates elapsed and remaining time on the server from event timestamps.
Supports 5-minute and 10-minute break tracking without auto-resuming.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.productivity import (
    TimerConfigureRequest,
    TimerPauseRequest,
    TimerPreferenceRequest,
    TimerPreferenceResponse,
    TimerSessionResponse,
)
from app.services.productivity import ProductivityService

router = APIRouter(prefix="/timer", tags=["Focus Timer"])


@router.get("/active", response_model=TimerSessionResponse)
async def get_active_timer(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the current active or latest configured timer session for the user."""
    service = ProductivityService(db)
    return await service.get_active_timer(user)


@router.post("/configure", response_model=TimerSessionResponse)
async def configure_timer(
    req: TimerConfigureRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Configure or reset the focus timer target duration and subject."""
    service = ProductivityService(db)
    return await service.configure_timer(user, req)


@router.post("/start", response_model=TimerSessionResponse)
async def start_timer(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start the configured focus timer session."""
    service = ProductivityService(db)
    return await service.start_timer(user)


@router.post("/pause", response_model=TimerSessionResponse)
async def pause_timer(
    req: TimerPauseRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Pause the running focus timer.
    Optionally initiate a 5-minute ('short_5min') or 10-minute ('long_10min') break.
    """
    service = ProductivityService(db)
    return await service.pause_timer(user, req)


@router.post("/resume", response_model=TimerSessionResponse)
async def resume_timer(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Resume a paused focus timer and end any active break interval."""
    service = ProductivityService(db)
    return await service.resume_timer(user)


@router.post("/complete", response_model=TimerSessionResponse)
async def complete_timer(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually complete the current focus timer session and log study activity."""
    service = ProductivityService(db)
    return await service.complete_timer(user)


@router.post("/reset", response_model=TimerSessionResponse)
async def reset_timer(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reset the current focus timer back to its configured target duration."""
    service = ProductivityService(db)
    return await service.reset_timer(user)


@router.get("/preferences", response_model=TimerPreferenceResponse)
async def get_timer_preferences(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve saved timer preferences for the authenticated user."""
    service = ProductivityService(db)
    return await service.get_preferences(user)


@router.put("/preferences", response_model=TimerPreferenceResponse)
async def update_timer_preferences(
    req: TimerPreferenceRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Save default timer duration, break preferences, and sound settings."""
    service = ProductivityService(db)
    return await service.update_preferences(user, req)
