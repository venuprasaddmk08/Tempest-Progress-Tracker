"""
app/models/communication.py
────────────────────────────
Announcements, notifications, and study/focus timer sessions.

Study session persistence rationale:
- Only completed sessions are stored (start + end + duration).
- In-progress ticking is managed client-side; no repeated writes per second.
- This avoids write amplification while still building a productivity history.
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import NotificationCategory


class Announcement(Base):
    """
    A broadcast message from a teacher to either a specific class group
    or all classes they own/share.
    class_group_id = NULL means the announcement is global for that teacher's classes.
    """

    __tablename__ = "announcements"

    author_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    class_group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    author: Mapped["TeacherProfile"] = relationship(back_populates="announcements")
    class_group: Mapped["ClassGroup | None"] = relationship(back_populates="announcements")

    __table_args__ = (
        Index("ix_announcement_author_class", "author_id", "class_group_id"),
    )


class Notification(Base):
    """
    An in-app notification delivered to a single user (student or teacher).
    action_reference is a free-form string pointing to the related object
    (e.g. "leave_request:uuid" or "assignment:uuid") for deep-linking.
    """

    __tablename__ = "notifications"

    recipient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    category: Mapped[NotificationCategory] = mapped_column(
        String(32), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    action_reference: Mapped[str | None] = mapped_column(
        String(200), nullable=True,
        comment="Format: entity_type:uuid, e.g. leave_request:abc123"
    )

    recipient: Mapped["User"] = relationship(back_populates="notifications")

    __table_args__ = (
        Index("ix_notification_recipient_read", "recipient_id", "is_read"),
        Index("ix_notification_recipient_category", "recipient_id", "category"),
    )

    def __repr__(self) -> str:
        return (
            f"<Notification recipient={self.recipient_id} "
            f"category={self.category} read={self.is_read}>"
        )


class StudySession(Base):
    """
    A completed focus/study timer session for a student.
    Only finished sessions are persisted. Duration in seconds.
    """

    __tablename__ = "study_sessions"

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    started_at: Mapped[str] = mapped_column(String(32), nullable=False)
    ended_at: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False,
        comment="Elapsed seconds of focused study (ended_at - started_at)"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    student: Mapped["StudentProfile"] = relationship(back_populates="study_sessions")

    __table_args__ = (
        Index("ix_study_session_student_started", "student_id", "started_at"),
    )

