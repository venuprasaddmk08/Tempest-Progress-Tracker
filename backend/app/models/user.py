"""
app/models/user.py
──────────────────
User identity and role-specific profile models.

Design decision (documented as required by Phase 02):
─────────────────────────────────────────────────────
A single `users` table holds shared authentication fields (email,
hashed_password, is_verified, is_active) with a `role` discriminator.
Role-specific data lives in `student_profiles` and `teacher_profiles`.

Rationale:
- Avoids duplicating password-hashing, token, and OTP logic.
- Simplifies JWT subject: a single user UUID covers both roles.
- Preserves the requested Student (S######) / Teacher (T######) ID
  separation through dedicated profile tables.
- Supports future staff or admin roles without schema surgery.

Public ID generation (S/T + 6 digits):
- The DB enforces UNIQUE on `public_id` in each profile table.
- Application-layer collision-safe retry logic (see services/id_gen.py)
  generates a random 6-digit suffix and retries on IntegrityError.

Assumptions (not specified in Idea.docx):
- One user = one role (no dual roles in V1).
- Institution and academic-term scoping are not in scope for V1;
  the system serves a single institution per deployment.
- Timezone: UTC for all storage; IST display handled at API boundary.
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import UserRole


class User(Base):
    """Shared authentication identity for students and teachers."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(254), nullable=False, unique=True, index=True
    )
    hashed_password: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[UserRole] = mapped_column(String(16), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # OTP for email verification / forgot-password
    otp_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    otp_expires_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    otp_purpose: Mapped[str | None] = mapped_column(String(32), nullable=True)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    otp_created_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Relationships
    student_profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    teacher_profile: Mapped["TeacherProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(  # noqa: F821
        back_populates="recipient", cascade="all, delete-orphan"
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(  # noqa: F821
        back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_users_email_role", "email", "role"),
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email} role={self.role}>"


class StudentProfile(Base):
    """Student-specific data linked 1-1 to a User."""

    __tablename__ = "student_profiles"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    public_id: Mapped[str | None] = mapped_column(
        String(8), nullable=True, unique=True, index=True,
        comment="Format: S######, e.g. S123456. Assigned upon email verification."
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year_of_study: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user: Mapped["User"] = relationship(back_populates="student_profile")
    class_memberships: Mapped[list["ClassMembership"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )
    leave_requests: Mapped[list["LeaveRequest"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )
    appeals: Mapped[list["AttendanceAppeal"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )
    assignment_submissions: Mapped[list["AssignmentSubmission"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )
    study_sessions: Mapped[list["StudySession"]] = relationship(  # noqa: F821
        back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<StudentProfile public_id={self.public_id} name={self.full_name}>"


class TeacherProfile(Base):
    """Teacher-specific data linked 1-1 to a User."""

    __tablename__ = "teacher_profiles"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    public_id: Mapped[str | None] = mapped_column(
        String(8), nullable=True, unique=True, index=True,
        comment="Format: T######, e.g. T123456. Assigned upon email verification."
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    subject_specialisation: Mapped[str | None] = mapped_column(String(200), nullable=True)

    user: Mapped["User"] = relationship(back_populates="teacher_profile")
    owned_classes: Mapped[list["ClassGroup"]] = relationship(  # noqa: F821
        back_populates="owner", cascade="all, delete-orphan"
    )
    shared_access: Mapped[list["ClassShare"]] = relationship(  # noqa: F821
        back_populates="shared_with", cascade="all, delete-orphan"
    )
    invitations_sent: Mapped[list["Invitation"]] = relationship(  # noqa: F821
        back_populates="invited_by",
    )
    announcements: Mapped[list["Announcement"]] = relationship(  # noqa: F821
        back_populates="author", cascade="all, delete-orphan"
    )
    leave_decisions: Mapped[list["LeaveRequest"]] = relationship(  # noqa: F821
        back_populates="decided_by",
        foreign_keys="LeaveRequest.decided_by_id",
    )

    def __repr__(self) -> str:
        return f"<TeacherProfile public_id={self.public_id} name={self.full_name}>"


class RefreshToken(Base):
    """Persisted refresh tokens for JWT rotation and revocation."""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    issued_at: Mapped[str] = mapped_column(String(32), nullable=False)

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")

    __table_args__ = (
        Index("ix_refresh_tokens_user_revoked", "user_id", "revoked"),
    )

