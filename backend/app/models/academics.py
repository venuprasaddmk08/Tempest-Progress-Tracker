"""
app/models/academics.py
───────────────────────
Exams, marks, assignments, and assignment submissions.

Design decisions:
- Marks are stored as NUMERIC(6,2) via String + application-layer validation
  (SQLite has no native DECIMAL; PostgreSQL will use NUMERIC via type override).
  Using Decimal in application code for all arithmetic.
- Percentages are NEVER stored — derived at API layer from marks vs max_marks.
- Assessment names are teacher-supplied free-form strings.
- ExamSchedule separates the exam definition from its scheduling.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import AssignmentState, AssignmentStatus, ExamStatus, ExamType


class Exam(Base):
    """An exam definition belonging to a class group."""

    __tablename__ = "exams"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    exam_type: Mapped[ExamType] = mapped_column(
        String(32), default=ExamType.other, nullable=False
    )
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    max_marks: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False,
        comment="Maximum achievable marks; must be > 0"
    )
    exam_date: Mapped[str | None] = mapped_column(
        String(10), nullable=True, index=True, comment="YYYY-MM-DD"
    )
    start_time: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="HH:MM")
    end_time: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="HH:MM")
    venue: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    academic_term: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="e.g. Semester 1, Fall 2026"
    )
    status: Mapped[ExamStatus] = mapped_column(
        String(20), default=ExamStatus.draft, nullable=False, index=True
    )
    published_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="exams")
    created_by: Mapped["TeacherProfile | None"] = relationship()
    marks: Mapped[list["ExamMark"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_exam_class_date", "class_group_id", "exam_date"),
        Index("ix_exam_class_status", "class_group_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Exam id={self.id} name={self.name}>"


class ExamMark(Base):
    """
    Marks awarded to a student for an exam.
    marks_obtained must be <= exam.max_marks (enforced at service layer).
    """

    __tablename__ = "exam_marks"

    exam_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    marks_obtained: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    entered_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    published_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    exam: Mapped["Exam"] = relationship(back_populates="marks")
    student: Mapped["StudentProfile"] = relationship()
    entered_by: Mapped["TeacherProfile | None"] = relationship()
    audit_entries: Mapped[list["ExamMarkAuditEntry"]] = relationship(
        back_populates="exam_mark", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_exammark_exam_student"),
        Index("ix_exammark_student", "student_id"),
        Index("ix_exammark_exam_published", "exam_id", "is_published"),
    )


class ExamMarkAuditEntry(Base):
    """
    Immutable audit history for marks entry and corrections.
    Mandatory reason required when modifying published marks.
    """

    __tablename__ = "exam_mark_audits"

    exam_mark_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("exam_marks.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )
    previous_marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    new_marks: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    exam_mark: Mapped["ExamMark"] = relationship(back_populates="audit_entries")
    actor: Mapped["User | None"] = relationship()

    __table_args__ = (
        Index("ix_exammark_audit_mark", "exam_mark_id"),
    )


class Assignment(Base):
    """An assignment posted for a class group by a teacher."""

    __tablename__ = "assignments"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    due_date: Mapped[str | None] = mapped_column(
        String(10), nullable=True, index=True, comment="YYYY-MM-DD"
    )
    due_time: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="HH:MM")
    max_marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    status: Mapped[AssignmentState] = mapped_column(
        String(20), default=AssignmentState.draft, nullable=False, index=True
    )
    attachment_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="assignments")
    created_by: Mapped["TeacherProfile | None"] = relationship()
    submissions: Mapped[list["AssignmentSubmission"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_assignment_class_due", "class_group_id", "due_date"),
        Index("ix_assignment_class_status", "class_group_id", "status"),
    )


class AssignmentSubmission(Base):
    """
    A student's submission status for an assignment.
    One row per (assignment, student) pair.
    """

    __tablename__ = "assignment_submissions"

    assignment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assignments.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        String(20), default=AssignmentStatus.pending, nullable=False, index=True
    )
    submitted_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    marks_obtained: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_completed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True,
        comment="Student personal task completion marker"
    )
    completed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    submission_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    assignment: Mapped["Assignment"] = relationship(back_populates="submissions")
    student: Mapped["StudentProfile"] = relationship(back_populates="assignment_submissions")

    __table_args__ = (
        UniqueConstraint(
            "assignment_id", "student_id", name="uq_submission_assignment_student"
        ),
        Index("ix_submission_student_status", "student_id", "status"),
        Index("ix_submission_student_completed", "student_id", "is_completed"),
    )

