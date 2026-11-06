"""
app/models/enums.py
────────────────────
All SQLAlchemy-native enum types used across domain models.
Keeping enums in one file prevents circular imports and makes it easy
to audit valid state values.
"""
from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    student = "student"
    teacher = "teacher"


class AttendanceState(str, enum.Enum):
    present = "present"
    absent = "absent"
    late = "late"           # arrived but after period started
    excused = "excused"     # leave-approved absence


class LeaveStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    auto_rejected_review = "auto_rejected_review"  # 10h expired without action; in 2h review window
    expired = "expired"                           # 24h lifecycle elapsed without decision
    cancelled = "cancelled"                       # cancelled by student while pending


class AppealStatus(str, enum.Enum):
    pending = "pending"
    upheld = "upheld"       # attendance record corrected
    dismissed = "dismissed"


class InvitationStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"
    cancelled = "cancelled"
    expired = "expired"


class ShareStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"
    revoked = "revoked"


class SharePermission(str, enum.Enum):
    view = "view"
    mark_attendance = "mark_attendance"
    manage_roster = "manage_roster"
    manage_schedule = "manage_schedule"
    full_access = "full_access"


class TransferStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    cancelled = "cancelled"


class NotificationCategory(str, enum.Enum):
    attendance = "attendance"
    leave = "leave"
    assignment = "assignment"
    exam = "exam"
    announcement = "announcement"
    class_invite = "class_invite"
    invitation = "invitation"
    timetable = "timetable"
    appeal = "appeal"
    goals = "goals"
    reminder = "reminder"
    system = "system"


class OutboxStatus(str, enum.Enum):
    queued = "queued"
    processing = "processing"
    delivered = "delivered"
    failed = "failed"
    dead_letter = "dead_letter"


class AssignmentStatus(str, enum.Enum):
    pending = "pending"
    submitted = "submitted"
    completed = "completed"
    late_submitted = "late_submitted"
    missed = "missed"
    overdue = "overdue"


class AssignmentState(str, enum.Enum):
    draft = "draft"
    published = "published"
    closed = "closed"


class ExamStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    cancelled = "cancelled"


class ExamType(str, enum.Enum):
    midterm = "midterm"
    final = "final"
    unit_test = "unit_test"
    quiz = "quiz"
    practical = "practical"
    other = "other"


class MembershipStatus(str, enum.Enum):
    active = "active"
    left = "left"
    removed = "removed"


class DayOfWeek(str, enum.Enum):
    monday = "monday"
    tuesday = "tuesday"
    wednesday = "wednesday"
    thursday = "thursday"
    friday = "friday"
    saturday = "saturday"
    sunday = "sunday"


class TodoPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class TodoStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"


class TimerStatus(str, enum.Enum):
    configured = "configured"
    running = "running"
    paused = "paused"
    completed = "completed"
    reset = "reset"


class AnnouncementScope(str, enum.Enum):
    all_students = "all_students"
    class_specific = "class_specific"


class AnnouncementStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    archived = "archived"


