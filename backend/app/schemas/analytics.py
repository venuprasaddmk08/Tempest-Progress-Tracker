"""
app/schemas/analytics.py
────────────────────────
Pydantic schemas for Phase 11:
  - Attendance shortage scenario calculator
  - Read-optimized role-specific dashboards (student & teacher)
  - Class performance analytics & trends
  - Individual student academic & attendance overview
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
# Attendance Shortage Calculator
# ──────────────────────────────────────────────

class AttendanceCalculatorRequest(BaseModel):
    class_group_id: Optional[str] = Field(None, description="Optional class group ID")
    subject: Optional[str] = Field(None, description="Optional subject name")
    future_classes: int = Field(0, ge=0, description="Total planned future classes to simulate")
    future_attended: int = Field(0, ge=0, description="Planned classes to attend among future classes")
    # Optional override for what-if scenarios without persisted DB records
    current_conducted_override: Optional[int] = Field(None, ge=0, description="Override conducted classes")
    current_attended_override: Optional[int] = Field(None, ge=0, description="Override attended classes")


class AttendanceCalculatorResponse(BaseModel):
    subject: Optional[str] = None
    class_group_id: Optional[str] = None
    # Current status
    current_conducted: int
    current_attended: int
    current_percentage: float
    current_is_below_80: bool
    # Scenario inputs
    future_classes: int
    future_attended: int
    # Projected outcome
    projected_conducted: int
    projected_attended: int
    projected_percentage: float
    reaches_80_threshold: bool
    # Shortage / recovery calculation
    min_consecutive_needed_to_reach_80: int
    is_achievable_within_future_limit: bool
    # Assumptions & auditability
    assumptions: Dict[str, Any]


# ──────────────────────────────────────────────
# Shared Items & Summaries
# ──────────────────────────────────────────────

class StudentBelowThresholdItem(BaseModel):
    student_id: str
    public_id: str
    full_name: str
    roll_number: Optional[int] = None
    percentage: float
    conducted_classes: int
    attended_classes: int
    shortage_classes: int


class AttendanceTrendPoint(BaseModel):
    date: str
    total_conducted: int
    total_attended: int
    percentage: float


class SubjectAttendanceSummary(BaseModel):
    subject: str
    conducted_classes: int
    attended_classes: int
    absent_classes: int
    excused_classes: int
    percentage: float
    is_below_80: bool
    shortage_classes: int


class Below80WarningSummary(BaseModel):
    subject: str
    percentage: float
    conducted_classes: int
    attended_classes: int
    shortage_classes: int
    message: str


# ──────────────────────────────────────────────
# Student Dashboard
# ──────────────────────────────────────────────

class CalendarDaySummary(BaseModel):
    date: str
    status: str  # "present", "absent", "mixed", "holiday", "no_session"
    sessions_count: int


class StudentDashboardResponse(BaseModel):
    date_context: str
    has_class_membership: bool
    membership_status: str  # "enrolled" or "no_classes"
    enrolled_classes_count: int
    # Overall and subject attendance
    overall_attendance_percentage: float
    total_conducted_classes: int
    total_attended_classes: int
    subject_attendance: List[SubjectAttendanceSummary]
    below_80_warnings: List[Below80WarningSummary]
    attendance_streak: int
    # Calendar & Agendas
    next_7_days_agenda: List[Dict[str, Any]]
    monthly_calendar_summary: List[CalendarDaySummary]
    # Academic & Productivity Status
    upcoming_exams: List[Dict[str, Any]]
    pending_assignments: List[Dict[str, Any]]
    recent_announcements: List[Dict[str, Any]]
    unread_notifications_count: int
    incomplete_daily_goals_count: int
    completed_daily_goals_count: int
    pending_todos_count: int


# ──────────────────────────────────────────────
# Teacher Dashboard
# ──────────────────────────────────────────────

class ClassPerformanceSummaryItem(BaseModel):
    class_id: str
    class_name: str
    subject: str
    total_students: int
    average_attendance_percentage: float
    students_below_threshold: List[StudentBelowThresholdItem]
    pending_assignments_count: int
    recent_trend: List[AttendanceTrendPoint]


class TeacherDashboardResponse(BaseModel):
    date_context: str
    total_classes_count: int
    pending_leave_requests_count: int
    assignments_pending_grading_count: int
    pending_todos_count: int
    next_7_days_agenda: List[Dict[str, Any]]
    classes_performance: List[ClassPerformanceSummaryItem]


# ──────────────────────────────────────────────
# Class Performance & Individual Student Overview
# ──────────────────────────────────────────────

class ClassPerformanceDetailResponse(BaseModel):
    class_id: str
    class_name: str
    subject: str
    total_students: int
    average_attendance_percentage: float
    total_sessions_conducted: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    students_below_threshold: List[StudentBelowThresholdItem]
    attendance_trend: List[AttendanceTrendPoint]


class StudentOverviewResponse(BaseModel):
    student_id: str
    public_id: str
    full_name: str
    enrolled_classes: List[Dict[str, Any]]
    overall_attendance_percentage: float
    total_conducted_classes: int
    total_attended_classes: int
    subject_attendance: List[SubjectAttendanceSummary]
    below_80_warnings: List[Below80WarningSummary]
    attendance_streak: int
    marks_history: Dict[str, Any]
    assignments_summary: Dict[str, Any]

