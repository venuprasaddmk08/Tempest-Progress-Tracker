"""
app/schemas/notifications.py
─────────────────────────────
Pydantic schemas for the Phase-10 notification centre, outbox, and
user preferences endpoints.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import NotificationCategory, OutboxStatus


# ──────────────────────────────────────────────
# Notification
# ──────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: str
    recipient_id: str
    category: NotificationCategory
    title: str
    body: Optional[str] = None
    # 'message' alias kept for backwards-compat
    message: Optional[str] = None
    is_read: bool
    read_at: Optional[str] = None
    expires_at: Optional[str] = None
    action_reference: Optional[str] = None
    related_resource: Optional[str] = None
    event_key: Optional[str] = None
    created_at: str

    model_config = {"from_attributes": True}


class UnreadCountResponse(BaseModel):
    unread_count: int


# ──────────────────────────────────────────────
# Notification Preferences
# ──────────────────────────────────────────────

class NotificationPreferenceRequest(BaseModel):
    remind_classes: Optional[bool] = None
    remind_exams: Optional[bool] = None
    remind_assignments: Optional[bool] = None
    remind_goals: Optional[bool] = None
    email_notifications: Optional[bool] = None
    timezone: Optional[str] = Field(None, max_length=50)


class NotificationPreferenceResponse(BaseModel):
    user_id: str
    remind_classes: bool
    remind_exams: bool
    remind_assignments: bool
    remind_goals: bool
    email_notifications: bool
    timezone: str

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────
# Outbox (admin/dev inspection)
# ──────────────────────────────────────────────

class OutboxMessageResponse(BaseModel):
    id: str
    event_key: str
    event_type: str
    recipient_id: str
    category: NotificationCategory
    title: str
    status: OutboxStatus
    retry_count: int
    max_retries: int
    last_error: Optional[str] = None
    scheduled_for: Optional[str] = None
    processed_at: Optional[str] = None
    created_at: str

    model_config = {"from_attributes": True}

