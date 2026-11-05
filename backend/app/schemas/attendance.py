"""
app/schemas/attendance.py
─────────────────────────
Pydantic v2 schemas for attendance sessions, records, bulk marking,
audited corrections, attendance analytics/warnings, monthly calendar,
absence notices, and appeals.
"""
from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.models.enums import AttendanceState


# ── Roster & Student Selection ───────────────────────────────────────────────

class StudentRosterItem(BaseModel):
    student_id: str
    public_id: str
    full_name: str
    roll_number: Optional[int] = None
    email: str


class ClassRosterResponse(BaseModel):
    class_id: str
    class_name: str
    subject: str
    total_students: int
    students: List[StudentRosterItem]


# ── Bulk Attendance Marking ──────────────────────────────────────────────────

class StudentAttendanceInput(BaseModel):
    student_id: str
    state: AttendanceState = AttendanceState.present


class BulkAttendanceMarkRequest(BaseModel):
    class_group_id: str
    session_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    period_number: int = Field(..., ge=1, le=8, description="1 to 8")
    subject: Optional[str] = Field(None, max_length=200)
    timetable_slot_id: Optional[str] = None
    default_present: bool = True
    absent_student_ids: List[str] = Field(default_factory=list)
    student_states: Optional[List[StudentAttendanceInput]] = None


# ── Records & Sessions ───────────────────────────────────────────────────────

class AttendanceRecordResponse(BaseModel):
    id: str
    session_id: str
    student_id: str
    student_name: str
    student_public_id: str
    roll_number: Optional[int] = None
    state: str
    marked_by_id: Optional[str] = None
    marked_by_name: Optional[str] = None
    resolved_by_appeal_id: Optional[str] = None
    created_at: str
    updated_at: str


class AttendanceSessionResponse(BaseModel):
    id: str
    class_group_id: str
    class_name: str
    session_date: str
    period_number: int
    subject: str
    timetable_slot_id: Optional[str] = None
    opened_by_id: Optional[str] = None
    is_closed: bool
    total_records: int
    present_count: int
    absent_count: int
    excused_count: int
    records: List[AttendanceRecordResponse] = []


# ── Attendance Corrections & Audits ──────────────────────────────────────────

class AttendanceCorrectionRequest(BaseModel):
    new_state: AttendanceState
    reason: str = Field(..., min_length=3, max_length=500, description="Mandatory reason for audit")


class CorrectionAuditItem(BaseModel):
    id: str
    attendance_record_id: str
    from_state: str
    to_state: str
    actor_id: Optional[str] = None
    actor_name: Optional[str] = None
    reason: Optional[str] = None
    created_at: str


# ── Summaries, Aggregates & Warnings ─────────────────────────────────────────

class SubjectAttendanceItem(BaseModel):
    subject: str
    conducted_classes: int
    attended_classes: int
    absent_classes: int
    excused_classes: int
    percentage: float
    shortage_classes: int
    shortage_pct: float
    is_below_80: bool


class Below80WarningItem(BaseModel):
    subject: str
    percentage: float
    conducted_classes: int
    attended_classes: int
    shortage_classes: int
    message: str


class OverallAttendance(BaseModel):
    conducted_classes: int
    attended_classes: int
    absent_classes: int
    excused_classes: int
    percentage: float
    shortage_classes: int
    shortage_pct: float
    streak_days: int
    leave_policy: str


class StudentAttendanceSummaryResponse(BaseModel):
    student_id: str
    student_name: str
    overall: OverallAttendance
    subjects: List[SubjectAttendanceItem]
    below_80_warnings: List[Below80WarningItem]
    has_warning: bool


# ── Monthly Calendar ─────────────────────────────────────────────────────────

class CalendarClassItem(BaseModel):
    session_id: Optional[str] = None
    record_id: Optional[str] = None
    period_number: int
    subject: str
    teacher_name: Optional[str] = None
    status: str  # present, absent, excused, upcoming
    color_code: str  # green, red, blue, gray
    color_hex: str  # #22C55E, #EF4444, #3B82F6, #94A3B8


class CalendarDayItem(BaseModel):
    date: str
    overall_status: str  # present, absent, excused, mixed, upcoming, empty
    color_code: str
    color_hex: str
    classes: List[CalendarClassItem] = []


class MonthlyCalendarResponse(BaseModel):
    student_id: str
    year: int
    month: int
    days: Dict[str, CalendarDayItem]


# ── Absence Notices ──────────────────────────────────────────────────────────

class AbsenceNoticeResponse(BaseModel):
    id: str
    student_id: str
    attendance_record_id: str
    notice_date: str
    subject: Optional[str] = None
    period_number: Optional[int] = None
    expires_at: str
    is_active: bool


# ── Appeals ──────────────────────────────────────────────────────────────────

class CreateAppealRequest(BaseModel):
    attendance_record_id: str
    reason: str = Field(..., min_length=5, max_length=1000)
    note: Optional[str] = Field(None, max_length=1000)


class AppealDecisionRequest(BaseModel):
    decision: str = Field(..., pattern=r"^(upheld|dismissed)$")
    reviewer_note: Optional[str] = Field(None, max_length=1000)


class AppealResponse(BaseModel):
    id: str
    attendance_record_id: str
    student_id: str
    student_name: str
    session_date: str
    period_number: int
    subject: str
    reason: str
    status: str
    reviewer_id: Optional[str] = None
    reviewer_name: Optional[str] = None
    reviewer_note: Optional[str] = None
    decided_at: Optional[str] = None
    created_at: str

