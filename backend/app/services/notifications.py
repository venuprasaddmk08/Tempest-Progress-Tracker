"""
app/services/notifications.py
──────────────────────────────
Phase-10 Notification Centre service:
  - Idempotent notification dispatch via transactional outbox
  - In-app inbox management (list, read, mark-all-read)
  - Per-user preferences with mutable reminders / immutable critical events
  - Background sweep: process_outbox, schedule_reminders

Design note — session safety:
  All INSERT-or-ignore paths use a nested transaction (savepoint) rather than
  a full session.rollback() so that concurrent successful flushes in the same
  request are preserved even when a single idempotency-duplicate causes a
  constraint violation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academics import Assignment, Exam
from app.models.class_group import ClassMembership
from app.models.communication import (
    Notification,
    NotificationPreference,
    OutboxMessage,
)
from app.models.enums import (
    AssignmentState,
    ExamStatus,
    NotificationCategory,
    OutboxStatus,
)
from app.models.productivity import DailyGoal
from app.models.timetable import TimetableSlot
from app.models.user import StudentProfile, User
from app.schemas.notifications import NotificationPreferenceRequest


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class NotificationService:
    """All notification operations.  Pass an AsyncSession on construction."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ─────────────────────────────────────────────────────────
    # Dispatch (enqueue + immediate insert with dedup)
    # ─────────────────────────────────────────────────────────

    async def send(
        self,
        recipient_id: str,
        category: NotificationCategory,
        title: str,
        message: str,
        event_key: str,
        related_resource: Optional[str] = None,
        expires_at: Optional[str] = None,
        action_reference: Optional[str] = None,
        scheduled_for: Optional[str] = None,
    ) -> Optional[Notification]:
        """
        Enqueue an outbox entry and immediately insert the in-app Notification.
        Uses savepoint-scoped INSERT-or-ignore to stay idempotent without
        rolling back unrelated session state.
        Returns the Notification row (or None if deduped).
        """
        db = self.db

        # 1. Enqueue outbox (may already exist — ignore via savepoint)
        outbox_row = OutboxMessage(
            event_key=event_key,
            event_type=category.value,
            recipient_id=recipient_id,
            category=category,
            title=title,
            message=message,
            related_resource=related_resource,
            scheduled_for=scheduled_for,
            status=OutboxStatus.queued,
        )
        db.add(outbox_row)
        try:
            async with db.begin_nested():  # savepoint — rollback only this insert on dup
                await db.flush()
        except IntegrityError:
            pass  # already exists — keep outer session intact

        # 2. Immediately insert Notification (idempotent)
        return await self._deliver_notification(
            recipient_id=recipient_id,
            category=category,
            title=title,
            message=message,
            event_key=event_key,
            related_resource=related_resource,
            expires_at=expires_at,
            action_reference=action_reference,
        )

    async def _deliver_notification(
        self,
        recipient_id: str,
        category: NotificationCategory,
        title: str,
        message: str,
        event_key: str,
        related_resource: Optional[str] = None,
        expires_at: Optional[str] = None,
        action_reference: Optional[str] = None,
    ) -> Optional[Notification]:
        """
        Insert a Notification row, deduplicating by (recipient_id, event_key).
        Uses a savepoint so a duplicate never rolls back surrounding work.
        Returns the new row or None if it already existed.
        """
        db = self.db

        # SELECT-first check is cheap and avoids the exception path in the common case
        existing = await db.scalar(
            select(Notification).where(
                Notification.recipient_id == recipient_id,
                Notification.event_key == event_key,
            )
        )
        if existing:
            return None

        notif = Notification(
            recipient_id=recipient_id,
            category=category,
            title=title,
            body=message,
            event_key=event_key,
            related_resource=related_resource,
            expires_at=expires_at,
            action_reference=action_reference,
        )
        db.add(notif)
        try:
            async with db.begin_nested():  # savepoint
                await db.flush()
        except IntegrityError:
            # Race condition between SELECT and INSERT — already exists, that's fine
            return None

        await db.refresh(notif)
        return notif

    # ─────────────────────────────────────────────────────────
    # Inbox Management
    # ─────────────────────────────────────────────────────────

    async def list_notifications(
        self,
        user: User,
        is_read: Optional[bool] = None,
        category: Optional[NotificationCategory] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Notification]:
        db = self.db
        q = (
            select(Notification)
            .where(
                Notification.recipient_id == user.id,
                Notification.deleted_at.is_(None),
            )
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if is_read is not None:
            q = q.where(Notification.is_read == is_read)
        if category is not None:
            q = q.where(Notification.category == category)
        result = await db.execute(q)
        return list(result.scalars().all())

    async def get_unread_count(self, user: User) -> int:
        db = self.db
        result = await db.scalar(
            select(func.count(Notification.id)).where(
                Notification.recipient_id == user.id,
                Notification.is_read == False,  # noqa: E712
                Notification.deleted_at.is_(None),
            )
        )
        return result or 0

    async def mark_read(self, user: User, notification_id: str) -> Optional[Notification]:
        db = self.db
        notif = await db.scalar(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.recipient_id == user.id,
                Notification.deleted_at.is_(None),
            )
        )
        if notif is None:
            return None
        notif.is_read = True
        notif.read_at = _iso(_now_utc())
        db.add(notif)
        await db.flush()
        await db.refresh(notif)
        return notif

    async def mark_all_read(self, user: User) -> int:
        """Bulk-mark all unread notifications as read. Returns count updated."""
        db = self.db
        now_str = _iso(_now_utc())
        result = await db.execute(
            update(Notification)
            .where(
                Notification.recipient_id == user.id,
                Notification.is_read == False,  # noqa: E712
                Notification.deleted_at.is_(None),
            )
            .values(is_read=True, read_at=now_str)
        )
        return result.rowcount  # type: ignore[attr-defined]

    # ─────────────────────────────────────────────────────────
    # Preferences
    # ─────────────────────────────────────────────────────────

    async def get_preferences(self, user: User) -> NotificationPreference:
        db = self.db
        pref = await db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id
            )
        )
        if pref is None:
            pref = NotificationPreference(user_id=user.id)
            db.add(pref)
            await db.flush()
            await db.refresh(pref)
        return pref

    async def update_preferences(
        self, user: User, req: NotificationPreferenceRequest
    ) -> NotificationPreference:
        pref = await self.get_preferences(user)
        for field, val in req.model_dump(exclude_none=True).items():
            setattr(pref, field, val)
        self.db.add(pref)
        await self.db.flush()
        await self.db.refresh(pref)
        return pref

    # ─────────────────────────────────────────────────────────
    # Outbox Sweep (background job)
    # ─────────────────────────────────────────────────────────

    async def process_outbox(
        self, now: Optional[datetime] = None
    ) -> dict:
        """
        Process queued/failed outbox messages that are due for delivery.
        Each row is processed inside its own savepoint so a failure on one
        row never rolls back deliveries already made in the same sweep.
        Returns summary counts.
        """
        db = self.db
        now = now or _now_utc()
        now_str = _iso(now)

        # Fetch rows eligible for processing
        rows_result = await db.execute(
            select(OutboxMessage).where(
                OutboxMessage.status.in_([OutboxStatus.queued, OutboxStatus.failed]),
                OutboxMessage.deleted_at.is_(None),
            ).order_by(OutboxMessage.created_at.asc())
        )
        rows: list[OutboxMessage] = list(rows_result.scalars().all())

        # Filter: scheduled_for <= now (or no schedule = deliver immediately)
        eligible = [
            r for r in rows
            if r.scheduled_for is None or r.scheduled_for <= now_str
        ]

        delivered = 0
        failed = 0
        dead_lettered = 0

        for row in eligible:
            try:
                async with db.begin_nested():  # savepoint per row
                    # Mark as processing
                    row.status = OutboxStatus.processing
                    db.add(row)
                    await db.flush()

                    # Deliver notification (idempotent — uses its own savepoint)
                    await self._deliver_notification(
                        recipient_id=row.recipient_id,
                        category=row.category,
                        title=row.title,
                        message=row.message,
                        event_key=row.event_key,
                        related_resource=row.related_resource,
                    )

                    # Mark as delivered
                    row.status = OutboxStatus.delivered
                    row.processed_at = now_str
                    db.add(row)
                    await db.flush()

                delivered += 1

            except Exception as exc:
                # Savepoint was rolled back; re-fetch the row from DB
                row_fresh = await db.scalar(
                    select(OutboxMessage).where(OutboxMessage.id == row.id)
                )
                if row_fresh is None:
                    continue
                row_fresh.retry_count += 1
                row_fresh.last_error = str(exc)[:500]
                if row_fresh.retry_count >= row_fresh.max_retries:
                    row_fresh.status = OutboxStatus.dead_letter
                    dead_lettered += 1
                else:
                    row_fresh.status = OutboxStatus.failed
                    failed += 1
                db.add(row_fresh)
                await db.flush()

        return {
            "processed": len(eligible),
            "delivered": delivered,
            "failed": failed,
            "dead_lettered": dead_lettered,
        }

    # ─────────────────────────────────────────────────────────
    # Reminder Scheduling (background job)
    # ─────────────────────────────────────────────────────────

    async def schedule_reminders(
        self, now: Optional[datetime] = None
    ) -> dict:
        """
        Scan upcoming timetable slots, exams, assignments and daily goals.
        Enqueue reminder outbox entries for users who have opted in.
        Uses stable event_key so re-runs never duplicate entries.
        """
        db = self.db
        now = now or _now_utc()
        now_str = _iso(now)

        # --- helper: check user preference ---
        async def _prefs(user_id: str) -> Optional[NotificationPreference]:
            return await db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user_id
                )
            )

        scheduled_count = 0

        # 1. Daily Goal reminders (incomplete goals for today)
        today_str = now.strftime("%Y-%m-%d")
        goals_result = await db.execute(
            select(DailyGoal, StudentProfile).join(
                StudentProfile, StudentProfile.id == DailyGoal.student_id
            ).where(
                DailyGoal.goal_date == today_str,
                DailyGoal.is_completed == False,  # noqa: E712
                DailyGoal.deleted_at.is_(None),
            )
        )
        for goal, student in goals_result.all():
            prefs = await _prefs(student.user_id)
            if prefs is not None and not prefs.remind_goals:
                continue
            event_key = f"reminder:goal:{goal.id}:{today_str}"
            enqueued = await self._enqueue_reminder(
                recipient_id=student.user_id,
                category=NotificationCategory.goals,
                title="Daily Goal Reminder",
                message=f"You still have an incomplete goal today: \"{goal.description}\".",
                event_key=event_key,
                related_resource=f"goal:{goal.id}",
                scheduled_for=now_str,
            )
            if enqueued:
                scheduled_count += 1

        # 2. Exam reminders (exams in next 48 h)
        window_48h = _iso(now + timedelta(hours=48))

        exams_result = await db.execute(
            select(Exam).where(
                Exam.status == ExamStatus.published,
                Exam.exam_date.isnot(None),
                Exam.exam_date >= now_str[:10],
                Exam.exam_date <= window_48h[:10],
                Exam.deleted_at.is_(None),
            )
        )
        exams: list[Exam] = list(exams_result.scalars().all())

        for exam in exams:
            members_result = await db.execute(
                select(ClassMembership, StudentProfile).join(
                    StudentProfile, StudentProfile.id == ClassMembership.student_id
                ).where(
                    ClassMembership.class_group_id == exam.class_group_id,
                    ClassMembership.is_active == True,  # noqa: E712
                    ClassMembership.deleted_at.is_(None),
                )
            )
            for membership, student in members_result.all():
                prefs = await _prefs(student.user_id)
                if prefs is not None and not prefs.remind_exams:
                    continue
                event_key = f"reminder:exam:{exam.id}:student:{student.user_id}"
                enqueued = await self._enqueue_reminder(
                    recipient_id=student.user_id,
                    category=NotificationCategory.exam,
                    title=f"Upcoming Exam: {exam.name}",
                    message=f"Your exam \"{exam.name}\" is scheduled on {exam.exam_date}.",
                    event_key=event_key,
                    related_resource=f"exam:{exam.id}",
                    scheduled_for=now_str,
                )
                if enqueued:
                    scheduled_count += 1

        # 3. Assignment deadline reminders (due today or within next 24 h)
        window_24h = _iso(now + timedelta(hours=24))

        assignments_result = await db.execute(
            select(Assignment).where(
                Assignment.status == AssignmentState.published,
                Assignment.due_date.isnot(None),
                Assignment.due_date >= now_str[:10],
                Assignment.due_date <= window_24h[:10],
                Assignment.deleted_at.is_(None),
            )
        )
        assignments: list[Assignment] = list(assignments_result.scalars().all())

        for asgn in assignments:
            members_result = await db.execute(
                select(ClassMembership, StudentProfile).join(
                    StudentProfile, StudentProfile.id == ClassMembership.student_id
                ).where(
                    ClassMembership.class_group_id == asgn.class_group_id,
                    ClassMembership.is_active == True,  # noqa: E712
                    ClassMembership.deleted_at.is_(None),
                )
            )
            for membership, student in members_result.all():
                prefs = await _prefs(student.user_id)
                if prefs is not None and not prefs.remind_assignments:
                    continue
                event_key = f"reminder:assignment:{asgn.id}:student:{student.user_id}"
                enqueued = await self._enqueue_reminder(
                    recipient_id=student.user_id,
                    category=NotificationCategory.assignment,
                    title=f"Assignment Due Soon: {asgn.title}",
                    message=(
                        f"Assignment \"{asgn.title}\" is due on {asgn.due_date}. "
                        "Submit before the deadline!"
                    ),
                    event_key=event_key,
                    related_resource=f"assignment:{asgn.id}",
                    scheduled_for=now_str,
                )
                if enqueued:
                    scheduled_count += 1

        return {"reminders_scheduled": scheduled_count}

    async def _enqueue_reminder(
        self,
        recipient_id: str,
        category: NotificationCategory,
        title: str,
        message: str,
        event_key: str,
        related_resource: Optional[str],
        scheduled_for: str,
    ) -> bool:
        """
        Insert outbox row for a reminder if not already queued or delivered.
        Uses a savepoint so a duplicate never corrupts the outer session.
        Returns True if a new row was created, False if already existed.
        """
        db = self.db

        # Check if already enqueued in outbox (any status)
        existing_outbox = await db.scalar(
            select(OutboxMessage).where(OutboxMessage.event_key == event_key)
        )
        if existing_outbox is not None:
            return False  # already scheduled / delivered — idempotent

        # Also check if already delivered as notification
        existing_notif = await db.scalar(
            select(Notification).where(
                Notification.recipient_id == recipient_id,
                Notification.event_key == event_key,
            )
        )
        if existing_notif is not None:
            return False  # already in inbox

        row = OutboxMessage(
            event_key=event_key,
            event_type=category.value,
            recipient_id=recipient_id,
            category=category,
            title=title,
            message=message,
            related_resource=related_resource,
            scheduled_for=scheduled_for,
            status=OutboxStatus.queued,
        )
        db.add(row)
        try:
            async with db.begin_nested():  # savepoint — protects outer session
                await db.flush()
            return True
        except IntegrityError:
            return False  # duplicate — concurrent insert or stale SELECT; still idempotent

    # ─────────────────────────────────────────────────────────
    # Outbox Inspection
    # ─────────────────────────────────────────────────────────

    async def list_outbox(
        self,
        status: Optional[OutboxStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[OutboxMessage]:
        db = self.db
        q = (
            select(OutboxMessage)
            .where(OutboxMessage.deleted_at.is_(None))
            .order_by(OutboxMessage.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if status is not None:
            q = q.where(OutboxMessage.status == status)
        result = await db.execute(q)
        return list(result.scalars().all())
