"""
app/routers/announcements.py
────────────────────────────
API routes for teacher-authored announcements targeting all students or specific classes.
Supports draft, published, and archived states, with mandatory retraction audit logs.
"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.productivity import (
    AnnouncementCreateRequest,
    AnnouncementResponse,
    AnnouncementRetractRequest,
    AnnouncementUpdateRequest,
)
from app.services.productivity import ProductivityService

router = APIRouter(prefix="/announcements", tags=["Announcements"])


@router.post("", response_model=AnnouncementResponse, status_code=status.HTTP_201_CREATED)
async def create_announcement(
    req: AnnouncementCreateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new announcement targeting all students or specific classes.
    Only classes owned or co-taught with valid share access may be targeted.
    """
    service = ProductivityService(db)
    return await service.create_announcement(user.teacher_profile, user, req)


@router.get("", response_model=List[AnnouncementResponse])
async def list_announcements(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    include_archived: bool = Query(False, description="Include retracted / expired announcements"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List announcements visible to the authenticated user.
    Students see broadcasts and announcements for classes they are actively enrolled in.
    Teachers see their authored announcements and announcements for classes they teach.
    """
    service = ProductivityService(db)
    return await service.list_announcements(
        user,
        limit=limit,
        offset=offset,
        include_archived=include_archived,
    )


@router.patch("/{announcement_id}", response_model=AnnouncementResponse)
async def update_announcement(
    announcement_id: str,
    req: AnnouncementUpdateRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Edit an announcement authored by the teacher, logging an audit record."""
    service = ProductivityService(db)
    return await service.update_announcement(user.teacher_profile, user, announcement_id, req)


@router.post("/{announcement_id}/publish", response_model=AnnouncementResponse)
async def publish_announcement(
    announcement_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Publish a draft announcement and dispatch notifications to eligible recipients."""
    service = ProductivityService(db)
    return await service.publish_announcement(user.teacher_profile, user, announcement_id)


@router.post("/{announcement_id}/retract", response_model=AnnouncementResponse)
async def retract_announcement(
    announcement_id: str,
    req: AnnouncementRetractRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Retract an announcement with a mandatory justification audit note."""
    service = ProductivityService(db)
    return await service.retract_announcement(user.teacher_profile, user, announcement_id, req)
