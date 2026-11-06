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
from app.models.enums import (
    AnnouncementScope,
    AnnouncementStatus,
    NotificationCategory,
)


class Announcement(Base):
    """
    A broadcast message from a teacher to either all connected students
    or one/more specific class groups.
    """

    __tablename__ = "announcements"

    author_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    class_group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=True, index=True,
        comment="Primary target class group if single-target, or NULL if multi/global"
    )
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    target_scope: Mapped[AnnouncementScope] = mapped_column(
        String(20), default=AnnouncementScope.class_specific, nullable=False, index=True
    )
    status: Mapped[AnnouncementStatus] = mapped_column(
        String(20), default=AnnouncementStatus.draft, nullable=False, index=True
    )
    published_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    author: Mapped["TeacherProfile"] = relationship(back_populates="announcements")
    class_group: Mapped["ClassGroup | None"] = relationship(back_populates="announcements")
    targets: Mapped[list["AnnouncementTarget"]] = relationship(
        back_populates="announcement", cascade="all, delete-orphan"
    )
    audit_entries: Mapped[list["AnnouncementAuditEntry"]] = relationship(
        back_populates="announcement", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_announcement_author_class", "author_id", "class_group_id"),
        Index("ix_announcement_status_scope", "status", "target_scope"),
    )


class AnnouncementTarget(Base):
    """
    Junction mapping an announcement to multiple targeted class groups.
    """

    __tablename__ = "announcement_targets"

    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    announcement: Mapped["Announcement"] = relationship(back_populates="targets")
    class_group: Mapped["ClassGroup"] = relationship()

    __table_args__ = (
        UniqueConstraint("announcement_id", "class_group_id", name="uq_announcement_target_class"),
    )


class AnnouncementAuditEntry(Base):
    """
    Audit log for announcement edits, publishing, and retractions.
    """

    __tablename__ = "announcement_audits"

    announcement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("announcements.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    announcement: Mapped["Announcement"] = relationship(back_populates="audit_entries")
    actor: Mapped["User | None"] = relationship()

    __table_args__ = (
        Index("ix_announcement_audit_announcement", "announcement_id"),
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

