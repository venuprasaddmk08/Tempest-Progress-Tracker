"""
app/background_jobs/notification_outbox.py
───────────────────────────────────────────
Background sweep: process queued / failed outbox messages and
deliver in-app notifications idempotently.

Call via the job trigger endpoint:
  POST /api/v1/jobs/notifications/process
Or schedule with APScheduler / cron as needed.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.notifications import NotificationService


async def run_outbox_sweep(
    db: AsyncSession,
    now: Optional[datetime] = None,
) -> dict:
    """
    Process all queued / failed outbox messages that are due for delivery.

    Returns a summary dict:
      {processed: int, delivered: int, failed: int, dead_lettered: int}
    """
    service = NotificationService(db)
    return await service.process_outbox(now=now)

