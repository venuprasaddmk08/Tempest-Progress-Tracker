"""
app/background_jobs/reminder_scheduler.py
──────────────────────────────────────────
Background sweep: schedule reminder notifications for upcoming events
while respecting per-user preferences.

Call via the job trigger endpoint:
  POST /api/v1/jobs/notifications/reminders
Or schedule with APScheduler / cron as needed.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.notifications import NotificationService


async def run_reminder_scheduling(
    db: AsyncSession,
    now: Optional[datetime] = None,
) -> dict:
    """
    Scan upcoming timetable slots, exams, assignments, and daily goals.
    Enqueue outbox reminder rows idempotently for enrolled students.

    Returns:
      {reminders_scheduled: int}
    """
    service = NotificationService(db)
    return await service.schedule_reminders(now=now)

