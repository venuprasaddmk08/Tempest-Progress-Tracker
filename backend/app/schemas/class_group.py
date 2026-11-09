"""
app/schemas/class_group.py
──────────────────────────
Pydantic schemas for class groups, invitations, roster, and sharing.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field

from app.models.enums import InvitationStatus, MembershipStatus, SharePermission, ShareStatus


# ── Class Groups ─────────────────────────────────────────────────────────────

class CreateClassRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200, description="e.g. Computer Networks - Section A")
    subject: str = Field(..., min_length=2, max_length=200, description="Subject name or code")
    description: Optional[str] = None
    academic_year: Optional[str] = Field(None, max_length=20, description="e.g. 2025-26")
    section: Optional[str] = Field(None, max_length=20, description="e.g. Sec-B")


class UpdateClassRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    subject: Optional[str] = Field(None, min_length=2, max_length=200)
    description: Optional[str] = None
    academic_year: Optional[str] = Field(None, max_length=20)
    section: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None


class ClassResponse(BaseModel):
    id: str
    owner_id: str
    owner_name: str
    name: str
    subject: str
    description: Optional[str] = None
    academic_year: Optional[str] = None
    section: Optional[str] = None
    is_active: bool
    is_owner: bool
    my_permission: Optional[str] = None
    student_count: int


# ── Student View of Classes ──────────────────────────────────────────────────

class StudentClassItem(BaseModel):
    class_id: str
    name: str
    subject: str
    section: Optional[str] = None
    teacher_name: str
    teacher_public_id: str
    roll_number: int
    membership_status: MembershipStatus
    is_active: bool


# ── Invitations ──────────────────────────────────────────────────────────────

class InviteStudentRequest(BaseModel):
    identifier: str = Field(..., description="Student Public ID (S######) or registered Email")


class InvitationResponse(BaseModel):
    id: str
    class_group_id: str
    class_name: str
    subject: str
    inviter_name: str
    invitee_email: str
    student_public_id: Optional[str] = None
    status: InvitationStatus
    created_at: str
    expires_at: Optional[str] = None


# ── Roster & Membership ──────────────────────────────────────────────────────

class RosterMemberItem(BaseModel):
    membership_id: str
    student_id: str
    student_public_id: str
    student_name: str
    student_email: str
    roll_number: int
    status: MembershipStatus
    joined_at: str
    left_at: Optional[str] = None


class PaginatedRosterResponse(BaseModel):
    class_id: str
    class_name: str
    total_members: int
    page: int
    page_size: int
    items: List[RosterMemberItem]


# ── Teacher-to-Teacher Sharing ───────────────────────────────────────────────

class ShareClassRequest(BaseModel):
    teacher_identifier: str = Field(..., description="Teacher Public ID (T######) or registered Email")
    permission: SharePermission = SharePermission.mark_attendance
    subject_offering: Optional[str] = Field(None, max_length=200, description="Optional distinct subject offering")


class ShareClassResponse(BaseModel):
    id: str
    class_group_id: str
    class_name: str
    owner_name: str
    shared_with_id: str
    shared_with_name: str
    shared_with_public_id: str
    permission: SharePermission
    status: ShareStatus
    subject_offering: Optional[str] = None


class ConnectedTeacherItem(BaseModel):
    teacher_id: str
    teacher_public_id: str
    teacher_name: str
    department: Optional[str] = None
    classes_taught: List[str]


# ── Class Discussion / Chat ──────────────────────────────────────────────────

class CreateClassMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000, description="Chat message content")


class ClassMessageResponse(BaseModel):
    id: str
    class_group_id: str
    sender_user_id: str
    sender_name: str
    sender_role: str
    sender_public_id: str
    content: str
    created_at: str

    model_config = {"from_attributes": True}

