"""
app/schemas/leave.py
────────────────────
Pydantic v2 schemas for student leave requests, teacher decisions,
audit history, countdown deadline timestamps, and post-leave checks.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


class CreateLeaveRequest(BaseModel):
    class_group_id: str
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    reason: str = Field(..., min_length=5, max_length=1000)
    attendance_session_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "CreateLeaveRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


class LeaveDecisionRequest(BaseModel):
    decision: str = Field(..., pattern=r"^(approved|rejected)$")
    reason: Optional[str] = Field(None, max_length=1000, description="Mandatory for rejection")

    @model_validator(mode="after")
    def validate_rejection_reason(self) -> "LeaveDecisionRequest":
        if self.decision == "rejected" and (not self.reason or not self.reason.strip()):
            raise ValueError("A reason is mandatory when rejecting a leave request.")
        return self


class LeaveAuditEntryResponse(BaseModel):
    id: str
    actor_id: Optional[str] = None
    actor_name: str
    from_status: Optional[str] = None
    to_status: str
    note: Optional[str] = None
    created_at: str


class LeaveRequestResponse(BaseModel):
    id: str
    student_id: str
    student_name: str
    student_public_id: str
    class_group_id: str
    class_name: str
    subject: str
    start_date: str
    end_date: str
    reason: str
    status: str
    decided_by_id: Optional[str] = None
    decided_by_name: Optional[str] = None
    decided_at: Optional[str] = None
    decision_reason: Optional[str] = None
    teacher_response_deadline: str
    review_window_ends_at: Optional[str] = None
    expires_at: str
    created_at: str
    audit_history: List[LeaveAuditEntryResponse] = []


class PostLeaveCheckResult(BaseModel):
    leave_id: str
    student_id: str
    student_name: str
    class_name: str
    missed_conducted_sessions: int
    unexcused_absences_count: int
    alert_triggered: bool
    message: str

