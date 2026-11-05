"""
app/background_jobs/leave_expiry.py
───────────────────────────────────
Background job worker for automated leave request lifecycle sweeps.
Idempotent, repeatable, and resilient to delayed execution.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.leave import LeaveService

log = logging.getLogger("tempest.jobs.leave_expiry")


async def run_leave_lifecycle_sweep(
    db: AsyncSession, as_of_time: Optional[datetime] = None
) -> dict:
    """
    Execute an idempotent sweep of leave requests against persisted deadlines:
    1. Pending requests past 10-hour teacher_response_deadline -> auto_rejected_review
    2. Review window requests past review_window_ends_at -> permanently rejected
    3. Active requests past 24-hour expires_at -> expired
    """
    service = LeaveService(db)
    stats = await service.sweep_deadlines(as_of_time=as_of_time)
    log.info(
        "Leave lifecycle sweep completed",
        extra={
            "to_auto_rejected_review": stats["to_auto_rejected_review"],
            "to_rejected": stats["to_rejected"],
            "to_expired": stats["to_expired"],
            "processed_at": stats["processed_at"],
        },
    )
    return stats

