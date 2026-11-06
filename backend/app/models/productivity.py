"""
app/models/productivity.py
──────────────────────────
Personal to-do items, daily goals, focus timer sessions, and timer preferences.
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TimerStatus, TodoPriority, TodoStatus


class TodoItem(Base):
    """
    A personal to-do item for any authenticated user (student or teacher).
    Strictly private to the author.
    """

    __tablename__ = "todo_items"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True, comment="YYYY-MM-DD")
    priority: Mapped[TodoPriority] = mapped_column(
        String(16), default=TodoPriority.medium, nullable=False, index=True
    )
    status: Mapped[TodoStatus] = mapped_column(
        String(16), default=TodoStatus.pending, nullable=False, index=True
    )
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    user: Mapped["User"] = relationship()

    __table_args__ = (
        Index("ix_todo_user_status", "user_id", "status"),
        Index("ix_todo_user_due", "user_id", "due_date"),
    )


class DailyGoal(Base):
    """
    A student's daily goal for self-directed study and productivity tracking.
    """

    __tablename__ = "daily_goals"

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    goal_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True, comment="YYYY-MM-DD")
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    student: Mapped["StudentProfile"] = relationship()

    __table_args__ = (
        Index("ix_daily_goal_student_date", "student_id", "goal_date"),
        Index("ix_daily_goal_student_completed", "student_id", "is_completed"),
    )


class TimerSession(Base):
    """
    An interactive study / focus timer session.
    Calculates elapsed and remaining focus time on server from event timestamps.
    Supports 5-min and 10-min breaks without auto-resuming.
    """

    __tablename__ = "timer_sessions"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    target_duration_seconds: Mapped[int] = mapped_column(
        Integer, default=1500, nullable=False, comment="Target focus duration in seconds (e.g. 1500 = 25m)"
    )
    status: Mapped[TimerStatus] = mapped_column(
        String(20), default=TimerStatus.configured, nullable=False, index=True
    )
    started_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_resumed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    paused_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    elapsed_seconds: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="Total focused seconds completed so far"
    )
    break_type: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="e.g. short_5min, long_10min, custom"
    )
    break_started_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    break_duration_seconds: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="Accumulated break seconds"
    )

    user: Mapped["User"] = relationship()

    __table_args__ = (
        Index("ix_timer_user_status", "user_id", "status"),
    )


class TimerPreference(Base):
    """
    Per-user study timer configuration preferences.
    """

    __tablename__ = "timer_preferences"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True, index=True
    )
    default_duration_minutes: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    short_break_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    long_break_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    sound_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship()
