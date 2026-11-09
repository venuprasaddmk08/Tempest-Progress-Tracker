"""
app/models/class_group.py
─────────────────────────
Class group, subject, invitations, memberships, roll numbers, and
teacher-to-teacher class sharing.

Assumptions:
- A ClassGroup represents a cohort/section taught by an owning teacher.
- Multiple teachers can have shared (read + attendance) access via ClassShare.
- A student's roll number is assigned per class and preserved when new students join.
- Invitations are soft records; accepting creates a ClassMembership row.
"""
from __future__ import annotations

from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import InvitationStatus, MembershipStatus, SharePermission, ShareStatus, TransferStatus


class ClassGroup(Base):
    """A class cohort owned by a teacher."""

    __tablename__ = "class_groups"

    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    academic_year: Mapped[str | None] = mapped_column(String(20), nullable=True,
                                                       comment="e.g. 2025-26")
    section: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    owner: Mapped["TeacherProfile"] = relationship(back_populates="owned_classes")
    memberships: Mapped[list["ClassMembership"]] = relationship(
        back_populates="class_group", cascade="all, delete-orphan"
    )
    invitations: Mapped[list["Invitation"]] = relationship(
        back_populates="class_group", cascade="all, delete-orphan"
    )
    timetable_slots: Mapped[list["TimetableSlot"]] = relationship(  # noqa: F821
        back_populates="class_group", cascade="all, delete-orphan"
    )
    attendance_sessions: Mapped[list["AttendanceSession"]] = relationship(  # noqa: F821
        back_populates="class_group", cascade="all, delete-orphan"
    )
    announcements: Mapped[list["Announcement"]] = relationship(  # noqa: F821
        back_populates="class_group",
    )
    assignments: Mapped[list["Assignment"]] = relationship(  # noqa: F821
        back_populates="class_group", cascade="all, delete-orphan"
    )
    exams: Mapped[list["Exam"]] = relationship(  # noqa: F821
        back_populates="class_group", cascade="all, delete-orphan"
    )
    shared_access: Mapped[list["ClassShare"]] = relationship(
        back_populates="class_group", cascade="all, delete-orphan"
    )
    transfer_requests: Mapped[list["TimetableTransfer"]] = relationship(  # noqa: F821
        back_populates="class_group", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_class_groups_owner", "owner_id"),
    )

    def __repr__(self) -> str:
        return f"<ClassGroup id={self.id} name={self.name}>"


class ClassMembership(Base):
    """
    A student's membership in a class group.
    Roll number is assigned sequentially when first joined and preserved permanently.
    Status can be 'active', 'left', or 'removed'.
    """

    __tablename__ = "class_memberships"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    roll_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[MembershipStatus] = mapped_column(
        String(16), default=MembershipStatus.active, nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    left_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="memberships")
    student: Mapped["StudentProfile"] = relationship(back_populates="class_memberships")

    __table_args__ = (
        # A student can only have one membership record per class
        UniqueConstraint("class_group_id", "student_id", name="uq_membership_class_student"),
        # Roll numbers must be unique within a class
        UniqueConstraint("class_group_id", "roll_number", name="uq_membership_class_roll"),
        Index("ix_membership_class_student", "class_group_id", "student_id"),
        Index("ix_membership_class_status", "class_group_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ClassMembership class={self.class_group_id} student={self.student_id} roll={self.roll_number} status={self.status}>"


class Invitation(Base):
    """
    An invitation for a student to join a class group.
    Keeps invitation history separately from accepted memberships.
    """

    __tablename__ = "invitations"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    # Invited by teacher (may be owner or shared teacher)
    invited_by_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    # Invitee email (student may not have an account yet)
    invitee_email: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    # Linked once accepted
    student_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("student_profiles.id", ondelete="SET NULL"),
        nullable=True
    )
    status: Mapped[InvitationStatus] = mapped_column(
        String(16), default=InvitationStatus.pending, nullable=False, index=True
    )
    expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    responded_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="invitations")
    invited_by: Mapped["TeacherProfile | None"] = relationship(back_populates="invitations_sent")
    student: Mapped["StudentProfile | None"] = relationship()

    __table_args__ = (
        # Only one pending/accepted invitation per email per class
        UniqueConstraint(
            "class_group_id", "invitee_email",
            name="uq_invitation_class_email",
        ),
        Index("ix_invitation_email_status", "invitee_email", "status"),
    )


class ClassShare(Base):
    """
    Grants a second teacher shared access to a ClassGroup.
    The owner invites another teacher with specific permissions.
    The recipient must accept before shared access becomes active.
    """

    __tablename__ = "class_shares"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    shared_with_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    permission: Mapped[SharePermission] = mapped_column(
        String(32), default=SharePermission.mark_attendance, nullable=False
    )
    status: Mapped[ShareStatus] = mapped_column(
        String(16), default=ShareStatus.pending, nullable=False, index=True
    )
    subject_offering: Mapped[str | None] = mapped_column(
        String(200), nullable=True,
        comment="Optional distinct subject offering attached by shared teacher"
    )
    responded_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    class_group: Mapped["ClassGroup"] = relationship(back_populates="shared_access")
    shared_with: Mapped["TeacherProfile"] = relationship(back_populates="shared_access")

    __table_args__ = (
        UniqueConstraint("class_group_id", "shared_with_id", name="uq_share_class_teacher"),
        Index("ix_share_class_status", "class_group_id", "status"),
    )


class ClassMessage(Base):
    """
    A discussion message in a class chat room.
    Visible to all enrolled students and the class teachers.
    """

    __tablename__ = "class_messages"

    class_group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("class_groups.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    sender_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    sender_name: Mapped[str] = mapped_column(String(200), nullable=False)
    sender_role: Mapped[str] = mapped_column(String(20), nullable=False)  # "student" or "teacher"
    sender_public_id: Mapped[str] = mapped_column(String(50), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    class_group: Mapped["ClassGroup"] = relationship()
    sender_user: Mapped["User"] = relationship()  # noqa: F821

    __table_args__ = (
        Index("ix_class_message_class_created", "class_group_id", "created_at"),
    )

