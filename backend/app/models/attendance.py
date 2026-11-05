"""
app/models/attendance.py
────────────────────────
Attendance sessions, per-student records, leave requests,
leave audit history, and attendance appeals.

Attendance shortage formula (from Idea.docx):
  shortage_classes = required_classes - attended_classes
  shortage_pct     = (shortage_classes / required_classes) * 100
  Computed at API layer from counts; NOT stored as a column to avoid
  stale cached percentages.

Leave workflow lifecycle (documented interpretation from prompt pack):
  1. Teacher has 10 hours to approve or reject after submission.
  2. If approved, a 2-hour review window follows (decision can be revised).
  3. Full 24-hour lifecycle maximum — expires regardless of state.
  The background job sweeps every 15 minutes (LEAVE_EXPIRY_CRON).
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import AppealStatus, AttendanceState, LeaveStatus


class AttendanceSession(Base):
    """
    A single class period for which attendance is taken.
    Linked to both the ClassGroup and the specific TimetableSlot.
    The session_date + timetable_slot uniquely identify a real class occurrence.
    """

    __tablename__ = "attendance_sessions"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    timetable_slot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("timetable_slots.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    session_date: Mapped[str] = mapped_column(
        String(10), nullable=False, index=True, comment="YYYY-MM-DD"
    )
    period_number: Mapped[int] = mapped_column(nullable=False)
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Teacher who opened the session
    opened_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="attendance_sessions")
    timetable_slot: Mapped["TimetableSlot | None"] = relationship(
        back_populates="attendance_sessions"
    )
    opened_by: Mapped["TeacherProfile | None"] = relationship()
    records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Only one session per class per day per period
        UniqueConstraint(
            "class_group_id", "session_date", "period_number",
            name="uq_session_class_date_period",
        ),
        Index("ix_session_class_date", "class_group_id", "session_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<AttendanceSession class={self.class_group_id} "
            f"date={self.session_date} period={self.period_number}>"
        )


class AttendanceRecord(Base):
    """
    A single student's attendance state for one session.
    Uniqueness: a student can only have one record per session.
    """

    __tablename__ = "attendance_records"

    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    state: Mapped[AttendanceState] = mapped_column(
        String(16), default=AttendanceState.absent, nullable=False, index=True
    )
    marked_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    # Reference to the upheld appeal that last changed this state.
    resolved_by_appeal_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True,
        comment="UUID of the AttendanceAppeal that last changed this state; no FK to avoid cycle"
    )

    session: Mapped["AttendanceSession"] = relationship(back_populates="records")
    student: Mapped["StudentProfile"] = relationship(back_populates="attendance_records")
    marked_by: Mapped["TeacherProfile | None"] = relationship()
    appeals: Mapped[list["AttendanceAppeal"]] = relationship(
        back_populates="attendance_record",
        foreign_keys="AttendanceAppeal.attendance_record_id",
    )
    audit_history: Mapped[list["AttendanceCorrectionAudit"]] = relationship(
        back_populates="attendance_record", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
        Index("ix_attendance_student_session", "student_id", "session_id"),
        Index("ix_attendance_session_state", "session_id", "state"),
    )

    def __repr__(self) -> str:
        return (
            f"<AttendanceRecord session={self.session_id} "
            f"student={self.student_id} state={self.state}>"
        )


class AttendanceCorrectionAudit(Base):
    """
    Audit trail for changes and corrections made to an AttendanceRecord.
    Tracks previous state, new state, modifying teacher/actor, timestamp, and justification.
    """

    __tablename__ = "attendance_correction_audits"

    attendance_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance_records.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )
    from_state: Mapped[str] = mapped_column(String(16), nullable=False)
    to_state: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    attendance_record: Mapped["AttendanceRecord"] = relationship(back_populates="audit_history")
    actor: Mapped["User | None"] = relationship()


class AbsenceNotice(Base):
    """
    A student absence notice created when an attendance record is marked absent.
    Maintained visible to the end of the local day using an explicit expiry timestamp.
    """

    __tablename__ = "absence_notices"

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    attendance_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance_records.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    notice_date: Mapped[str] = mapped_column(
        String(10), nullable=False, index=True, comment="YYYY-MM-DD"
    )
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    period_number: Mapped[int | None] = mapped_column(nullable=True)
    expires_at: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True, comment="Expiry ISO timestamp (end of local day)"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    student: Mapped["StudentProfile"] = relationship()
    attendance_record: Mapped["AttendanceRecord"] = relationship()

    __table_args__ = (
        Index("ix_absence_notice_student_active", "student_id", "is_active"),
    )


class AttendanceAppeal(Base):
    """
    A student disputes an attendance record.
    Linked to the exact AttendanceRecord being contested.
    """

    __tablename__ = "attendance_appeals"

    attendance_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance_records.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[AppealStatus] = mapped_column(
        String(16), default=AppealStatus.pending, nullable=False, index=True
    )
    reviewer_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    attendance_record: Mapped["AttendanceRecord"] = relationship(
        back_populates="appeals",
        foreign_keys=[attendance_record_id],
    )
    student: Mapped["StudentProfile"] = relationship(back_populates="appeals")
    reviewer: Mapped["TeacherProfile | None"] = relationship()

    __table_args__ = (
        # Only one open appeal per attendance record per student
        UniqueConstraint(
            "attendance_record_id", "student_id",
            name="uq_appeal_record_student",
        ),
    )


class LeaveRequest(Base):
    """
    A student's leave request for absence from class.

    Lifecycle (see module docstring for detailed interpretation):
    - pending → approved / rejected / expired
    - Expiry enforced by background job at 24 hours from created_at.
    - approved_at marks when decision was made (for 2-hour review window).
    """

    __tablename__ = "leave_requests"

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    # Optional: target specific sessions (comma-sep session IDs or NULL = all-day)
    attendance_session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("attendance_sessions.id", ondelete="SET NULL"),
        nullable=True
    )
    start_date: Mapped[str] = mapped_column(
        String(10), nullable=False, index=True, comment="YYYY-MM-DD"
    )
    end_date: Mapped[str] = mapped_column(
        String(10), nullable=False, index=True, comment="YYYY-MM-DD"
    )
    leave_date: Mapped[str | None] = mapped_column(
        String(10), nullable=True, index=True, comment="Legacy/single-day YYYY-MM-DD"
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[LeaveStatus] = mapped_column(
        String(32), default=LeaveStatus.pending, nullable=False, index=True
    )
    decided_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    decided_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True,
        comment="created_at + 24 hours; expiry enforced by background job"
    )
    teacher_response_deadline: Mapped[str] = mapped_column(
        String(32), nullable=False,
        comment="created_at + 10 hours; teacher must respond by this time"
    )
    review_window_ends_at: Mapped[str | None] = mapped_column(
        String(32), nullable=True,
        comment="teacher_response_deadline + 2 hours; 2h review window before permanent auto-rejection"
    )

    student: Mapped["StudentProfile"] = relationship(back_populates="leave_requests")
    class_group: Mapped["ClassGroup"] = relationship()
    decided_by: Mapped["TeacherProfile | None"] = relationship(
        back_populates="leave_decisions",
        foreign_keys=[decided_by_id],
    )
    attendance_session: Mapped["AttendanceSession | None"] = relationship()
    audit_entries: Mapped[list["LeaveAuditEntry"]] = relationship(
        back_populates="leave_request",
        # NOTE: NO cascade here — audit rows must survive leave request deletion.
        # The FK on leave_audit_entries.leave_request_id uses ON DELETE SET NULL.
        passive_deletes=True,
    )

    __table_args__ = (
        Index("ix_leave_student_date_status", "student_id", "leave_date", "status"),
        Index("ix_leave_expires", "expires_at", "status"),
    )


class LeaveAuditEntry(Base):
    """
    Immutable audit trail for every status change on a LeaveRequest.
    Records are NEVER deleted (even when the leave request is deleted the
    audit entries are preserved via SET NULL on leave_request_id).
    """

    __tablename__ = "leave_audit_entries"

    leave_request_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("leave_requests.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    leave_request: Mapped["LeaveRequest | None"] = relationship(
        back_populates="audit_entries"
    )
    actor: Mapped["User | None"] = relationship()
