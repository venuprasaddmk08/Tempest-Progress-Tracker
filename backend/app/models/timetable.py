"""
app/models/timetable.py
───────────────────────
Timetable slot definitions and timetable transfer requests.

Timetable interpretation (from Idea.docx + prompt pack note):
─────────────────────────────────────────────────────────────
The source document lists 8 teaching periods and a lunch interval.
Although a "board divided into 10 hours" is mentioned, only the
explicitly listed periods are modelled. No additional periods are
invented.

TimetableSlot: recurring weekly slot (class, day, period number, times).
TimetableTransfer: a teacher requesting to transfer ownership of a slot
                   or entire class timetable to another teacher.
"""
from __future__ import annotations

from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import DayOfWeek, TransferStatus

# Maximum periods per day — the source lists 8 teaching periods + lunch
MAX_PERIOD_NUMBER = 9  # 1-8 teaching, 9 reserved for lunch/interval


class TimetableSlot(Base):
    """
    A recurring weekly period for a class group.

    period_number: 1–8 for teaching periods, 9 for lunch interval.
    start_time / end_time: stored as HH:MM strings (TIME in PG, TEXT in SQLite).
    """

    __tablename__ = "timetable_slots"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    day_of_week: Mapped[DayOfWeek] = mapped_column(
        String(16), nullable=False, index=True
    )
    period_number: Mapped[int] = mapped_column(
        Integer, nullable=False,
        comment="1–8 for teaching periods; 9 = lunch/interval"
    )
    subject: Mapped[str | None] = mapped_column(
        String(200), nullable=True,
        comment="Optional override; defaults to class_group.subject"
    )
    # Stored as HH:MM (24-hour) strings for SQLite compat; use Time() on PG
    start_time: Mapped[str] = mapped_column(String(5), nullable=False, comment="HH:MM")
    end_time: Mapped[str] = mapped_column(String(5), nullable=False, comment="HH:MM")
    room: Mapped[str | None] = mapped_column(String(100), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="timetable_slots")
    attendance_sessions: Mapped[list["AttendanceSession"]] = relationship(  # noqa: F821
        back_populates="timetable_slot"
    )

    __table_args__ = (
        # A class can only have one slot for the same period on the same day
        UniqueConstraint(
            "class_group_id", "day_of_week", "period_number",
            name="uq_slot_class_day_period",
        ),
        Index("ix_slot_class_day", "class_group_id", "day_of_week"),
    )

    def __repr__(self) -> str:
        return (
            f"<TimetableSlot class={self.class_group_id} "
            f"day={self.day_of_week} period={self.period_number}>"
        )


class TimetableTransfer(Base):
    """
    A request by a teacher to transfer a class group's timetable slot or ownership
    to another teacher. The receiving teacher must accept.
    """

    __tablename__ = "timetable_transfers"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    timetable_slot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("timetable_slots.id", ondelete="SET NULL"),
        nullable=True, index=True,
        comment="Specific slot being transferred, or NULL for entire class schedule"
    )
    from_teacher_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False
    )
    to_teacher_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False
    )
    status: Mapped[TransferStatus] = mapped_column(
        String(16), default=TransferStatus.pending, nullable=False, index=True
    )
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="transfer_requests")
    timetable_slot: Mapped["TimetableSlot | None"] = relationship()
    from_teacher: Mapped["TeacherProfile"] = relationship(foreign_keys=[from_teacher_id])
    to_teacher: Mapped["TeacherProfile"] = relationship(foreign_keys=[to_teacher_id])

    __table_args__ = (
        Index("ix_transfer_class_status", "class_group_id", "status"),
    )


class ScheduleException(Base):
    """
    Exceptions to recurring weekly schedules:
    - Holidays
    - Cancelled sessions
    - Rescheduled one-off sessions
    """

    __tablename__ = "schedule_exceptions"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    timetable_slot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("timetable_slots.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    exception_date: Mapped[str] = mapped_column(
        String(10), nullable=False, index=True, comment="YYYY-MM-DD"
    )
    is_cancelled: Mapped[bool] = mapped_column(default=True, nullable=False)
    rescheduled_start_time: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="HH:MM")
    rescheduled_end_time: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="HH:MM")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    class_group: Mapped["ClassGroup"] = relationship()
    timetable_slot: Mapped["TimetableSlot | None"] = relationship()

    __table_args__ = (
        Index("ix_schedule_exception_date", "class_group_id", "exception_date"),
    )

