"""
app/schemas/timetable.py
────────────────────────
Pydantic schemas for timetable slots, weekly/daily schedules,
conflict previews, and timetable transfer requests.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field

from app.models.enums import DayOfWeek, TransferStatus


# ── Timetable Slots ──────────────────────────────────────────────────────────

class CreateSlotRequest(BaseModel):
    day_of_week: DayOfWeek
    period_number: int = Field(..., ge=1, le=8, description="1–8 for teaching periods")
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$", description="HH:MM (24-hour)")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$", description="HH:MM (24-hour)")
    subject: Optional[str] = Field(None, max_length=200, description="Optional override of class subject")
    room: Optional[str] = Field(None, max_length=100)


class SlotResponse(BaseModel):
    id: str
    class_group_id: str
    class_name: str
    day_of_week: DayOfWeek
    period_number: int
    subject: str
    start_time: str
    end_time: str
    room: Optional[str] = None
    teacher_name: str


class DefaultPeriodSlot(BaseModel):
    period_number: int
    name: str
    start_time: str
    end_time: str
    is_teaching: bool


# ── Schedule Occurrences & Views ─────────────────────────────────────────────

class ScheduledClassItem(BaseModel):
    date: str  # YYYY-MM-DD
    day_of_week: str
    period_number: int
    slot_id: str
    class_id: str
    class_name: str
    section: Optional[str] = None
    subject: str
    start_time: str
    end_time: str
    room: Optional[str] = None
    teacher_name: str
    teacher_public_id: str
    is_cancelled: bool = False
    cancellation_reason: Optional[str] = None


class ScheduleExceptionRequest(BaseModel):
    timetable_slot_id: Optional[str] = None
    exception_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    is_cancelled: bool = True
    rescheduled_start_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    rescheduled_end_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    reason: Optional[str] = None


class ScheduleExceptionResponse(BaseModel):
    id: str
    class_group_id: str
    timetable_slot_id: Optional[str] = None
    exception_date: str
    is_cancelled: bool
    rescheduled_start_time: Optional[str] = None
    rescheduled_end_time: Optional[str] = None
    reason: Optional[str] = None


# ── Conflict Detection ───────────────────────────────────────────────────────

class ConflictDetail(BaseModel):
    conflict_type: str  # teacher_overlap | student_overlap | class_overlap | exam_overlap
    date: Optional[str] = None
    day_of_week: Optional[str] = None
    time_range: str  # e.g., "09:00-09:50"
    conflicting_event: str
    affected_entity: str
    message: str


class ConflictCheckResponse(BaseModel):
    has_conflicts: bool
    conflicts: List[ConflictDetail]


# ── Timetable Transfers ──────────────────────────────────────────────────────

class CreateTransferRequest(BaseModel):
    to_teacher_identifier: str = Field(..., description="Target teacher Public ID (T######) or registered email")
    timetable_slot_id: Optional[str] = Field(None, description="Specific slot ID or omit for entire class schedule")
    message: Optional[str] = None


class TransferResponse(BaseModel):
    id: str
    class_group_id: str
    class_name: str
    timetable_slot_id: Optional[str] = None
    from_teacher_id: str
    from_teacher_name: str
    to_teacher_id: str
    to_teacher_name: str
    status: TransferStatus
    message: Optional[str] = None
    created_at: str
    decided_at: Optional[str] = None
    expires_at: Optional[str] = None

