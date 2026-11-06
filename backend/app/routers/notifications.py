"""
app/routers/notifications.py
─────────────────────────────
Phase-10 Notification Centre API endpoints:
  - In-app inbox (list, read, mark-all-read, unread count)
  - Per-user preferences (mutable reminders, immutable critical events)
  - Outbox inspection (teacher/admin)
  - Dev/test job trigger endpoints (outbox sweep, reminder scheduling)
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.background_jobs.notification_outbox import run_outbox_sweep
from app.background_jobs.reminder_scheduler import run_reminder_scheduling
from app.dependencies.auth import get_current_user, require_teacher
from app.dependencies.db import get_db
from app.models.enums import NotificationCategory, OutboxStatus
from app.models.user import User
from app.schemas.notifications import (
    NotificationPreferenceRequest,
    NotificationPreferenceResponse,
    NotificationResponse,
    OutboxMessageResponse,
    UnreadCountResponse,
)
from app.services.notifications import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])
jobs_router = APIRouter(prefix="/jobs/notifications", tags=["Notification Jobs"])


# ──────────────────────────────────────────────
# Inbox Endpoints
# ──────────────────────────────────────────────

@router.get("", response_model=List[NotificationResponse])
async def list_notifications(
    is_read: Optional[bool] = Query(None, description="Filter by read state"),
    category: Optional[NotificationCategory] = Query(None, description="Filter by category"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List the authenticated user's in-app notifications, newest first.
    Optionally filter by read state and/or category.
    """
    service = NotificationService(db)
    notifications = await service.list_notifications(
        user, is_read=is_read, category=category, limit=limit, offset=offset
    )
    return [
        NotificationResponse(
            id=n.id,
            recipient_id=n.recipient_id,
            category=n.category,
            title=n.title,
            body=n.body,
            message=n.body,
            is_read=n.is_read,
            read_at=n.read_at,
            expires_at=n.expires_at,
            action_reference=n.action_reference,
            related_resource=n.related_resource,
            event_key=n.event_key,
            created_at=n.created_at.isoformat(),
        )
        for n in notifications
    ]


@router.get("/unread-count", response_model=UnreadCountResponse)
async def get_unread_count(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the count of unread notifications for the authenticated user."""
    service = NotificationService(db)
    count = await service.get_unread_count(user)
    return UnreadCountResponse(unread_count=count)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    status_code=status.HTTP_200_OK,
)
async def mark_notification_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a single notification as read. Only the recipient can mark their own."""
    from fastapi import HTTPException

    service = NotificationService(db)
    notif = await service.mark_read(user, notification_id)
    if notif is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return NotificationResponse(
        id=notif.id,
        recipient_id=notif.recipient_id,
        category=notif.category,
        title=notif.title,
        body=notif.body,
        message=notif.body,
        is_read=notif.is_read,
        read_at=notif.read_at,
        expires_at=notif.expires_at,
        action_reference=notif.action_reference,
        related_resource=notif.related_resource,
        event_key=notif.event_key,
        created_at=notif.created_at.isoformat(),
    )


@router.post(
    "/read-all",
    status_code=status.HTTP_200_OK,
)
async def mark_all_read(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bulk-mark all unread notifications as read for the authenticated user."""
    service = NotificationService(db)
    count = await service.mark_all_read(user)
    return {"marked_read": count}


# ──────────────────────────────────────────────
# Preferences Endpoints
# ──────────────────────────────────────────────

@router.get("/preferences", response_model=NotificationPreferenceResponse)
async def get_preferences(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the authenticated user's notification preferences. Defaults are created on first access."""
    service = NotificationService(db)
    pref = await service.get_preferences(user)
    return NotificationPreferenceResponse(
        user_id=pref.user_id,
        remind_classes=pref.remind_classes,
        remind_exams=pref.remind_exams,
        remind_assignments=pref.remind_assignments,
        remind_goals=pref.remind_goals,
        email_notifications=pref.email_notifications,
        timezone=pref.timezone,
    )


@router.put("/preferences", response_model=NotificationPreferenceResponse)
async def update_preferences(
    req: NotificationPreferenceRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update notification preferences.
    Only optional reminder toggles are user-controllable.
    Critical workflow notifications (leave, attendance, security) are always delivered.
    """
    service = NotificationService(db)
    pref = await service.update_preferences(user, req)
    return NotificationPreferenceResponse(
        user_id=pref.user_id,
        remind_classes=pref.remind_classes,
        remind_exams=pref.remind_exams,
        remind_assignments=pref.remind_assignments,
        remind_goals=pref.remind_goals,
        email_notifications=pref.email_notifications,
        timezone=pref.timezone,
    )


# ──────────────────────────────────────────────
# Outbox Inspection (Teacher / Admin)
# ──────────────────────────────────────────────

@router.get("/outbox", response_model=List[OutboxMessageResponse])
async def inspect_outbox(
    status: Optional[OutboxStatus] = Query(None, description="Filter by outbox status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Inspect the notification outbox — view queued, failed, dead-lettered messages.
    Restricted to teachers and administrators.
    """
    service = NotificationService(db)
    rows = await service.list_outbox(status=status, limit=limit, offset=offset)
    return [
        OutboxMessageResponse(
            id=r.id,
            event_key=r.event_key,
            event_type=r.event_type,
            recipient_id=r.recipient_id,
            category=r.category,
            title=r.title,
            status=r.status,
            retry_count=r.retry_count,
            max_retries=r.max_retries,
            last_error=r.last_error,
            scheduled_for=r.scheduled_for,
            processed_at=r.processed_at,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


# ──────────────────────────────────────────────
# Job Trigger Endpoints (dev / test / ops)
# ──────────────────────────────────────────────

@jobs_router.post("/process", status_code=status.HTTP_200_OK)
async def trigger_outbox_sweep(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """
    Manually trigger an outbox sweep (deliver queued messages).
    Primarily for development and integration testing.
    """
    result = await run_outbox_sweep(db)
    return result


@jobs_router.post("/reminders", status_code=status.HTTP_200_OK)
async def trigger_reminder_scheduling(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """
    Manually trigger the reminder scheduler (enqueue upcoming-event reminders).
    Primarily for development and integration testing.
    """
    result = await run_reminder_scheduling(db)
    return result

