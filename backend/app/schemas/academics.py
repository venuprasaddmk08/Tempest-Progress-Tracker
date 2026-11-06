"""
app/schemas/academics.py
────────────────────────
Pydantic v2 schemas for examinations, marks, student performance trends,
audit trails, and assignments.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ── Exam Conflict Schemas ───────────────────────────────────────────────────

class ExamConflictItem(BaseModel):
    conflict_type: str = Field(..., description="'exam_overlap' or 'class_overlap'")
    student_id: str
    student_name: str
    student_public_id: str
    conflicting_title: str
    conflicting_subject: Optional[str] = None
    date: str
    start_time: str
    end_time: str
    message: str


class ExamConflictCheckResponse(BaseModel):
    has_conflicts: bool
    conflict_count: int
    conflicts: List[ExamConflictItem]


# ── Exam Request & Response Schemas ──────────────────────────────────────────

class ExamCreateRequest(BaseModel):
    class_group_id: str
    name: str = Field(..., min_length=1, max_length=200, description="Free-form custom exam name (e.g. Unit Test 1, Semester Final)")
    subject: Optional[str] = Field(None, max_length=200)
    academic_term: Optional[str] = Field(None, max_length=100, description="e.g. Semester 1, Fall 2026")
    exam_type: Optional[str] = Field("other", description="e.g. midterm, final, quiz, practical, other")
    max_marks: Decimal = Field(..., gt=0, le=1000, description="Maximum achievable marks; must be > 0")
    exam_date: str = Field(..., description="YYYY-MM-DD")
    start_time: str = Field(..., description="HH:MM (24-hour)")
    end_time: str = Field(..., description="HH:MM (24-hour)")
    venue: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    publish: bool = Field(False, description="Whether to publish immediately or save as draft")
    ignore_conflicts: bool = Field(False, description="Set True to override detected schedule conflicts")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Exam name cannot be blank.")
        return s

    @field_validator("end_time")
    @classmethod
    def validate_times(cls, v: str, info) -> str:
        start = info.data.get("start_time")
        if start and v <= start:
            raise ValueError("end_time must be later than start_time.")
        return v


class ExamUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    subject: Optional[str] = Field(None, max_length=200)
    academic_term: Optional[str] = Field(None, max_length=100)
    exam_type: Optional[str] = None
    max_marks: Optional[Decimal] = Field(None, gt=0, le=1000)
    exam_date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    description: Optional[str] = None
    ignore_conflicts: bool = Field(False)


class ExamResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    class_group_id: str
    class_name: str
    name: str
    subject: Optional[str] = None
    academic_term: Optional[str] = None
    exam_type: str
    max_marks: Decimal
    exam_date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    description: Optional[str] = None
    status: str
    is_published: bool
    published_at: Optional[str] = None
    created_by_name: Optional[str] = None
    total_candidates: int = 0
    marks_entered_count: int = 0
    marks_published: bool = False
    created_at: str


# ── Exam Marks Schemas ───────────────────────────────────────────────────────

class ExamMarkEntry(BaseModel):
    student_id: str
    marks_obtained: Decimal = Field(..., ge=0, description="Marks scored; must be non-negative")
    notes: Optional[str] = None


class BulkExamMarksRequest(BaseModel):
    marks: List[ExamMarkEntry] = Field(..., min_length=1)
    publish_now: bool = Field(False, description="Whether to publish immediately to students")


class ExamMarkCorrectionRequest(BaseModel):
    marks_obtained: Decimal = Field(..., ge=0, description="Updated marks obtained; must be non-negative")
    reason: Optional[str] = Field(None, description="Mandatory justification when correcting published marks")
    notes: Optional[str] = None


class ExamMarkAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    exam_mark_id: str
    actor_id: Optional[str] = None
    actor_name: str = "System"
    previous_marks: Optional[Decimal] = None
    new_marks: Decimal
    reason: Optional[str] = None
    created_at: str


class ExamMarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    exam_id: str
    exam_name: str
    subject: Optional[str] = None
    student_id: str
    student_name: str
    student_public_id: str
    marks_obtained: Decimal
    max_marks: Decimal
    percentage: Decimal
    is_published: bool
    published_at: Optional[str] = None
    entered_by_name: Optional[str] = None
    notes: Optional[str] = None
    audit_history: List[ExamMarkAuditResponse] = []


# ── Student Performance Trend & History Schemas ─────────────────────────────

class SubjectTrendPoint(BaseModel):
    exam_id: str
    exam_name: str
    exam_date: Optional[str] = None
    marks_obtained: Decimal
    max_marks: Decimal
    normalized_percentage: Decimal
    change_from_previous: Optional[Decimal] = None


class SubjectPerformanceSummary(BaseModel):
    subject: str
    sample_count: int
    average_percentage: Decimal
    highest_percentage: Decimal
    lowest_percentage: Decimal
    overall_improvement: Optional[Decimal] = Field(
        None, description="Difference between latest and earliest assessment normalized percentage"
    )
    trend_points: List[SubjectTrendPoint] = []


class StudentExamHistoryResponse(BaseModel):
    student_id: str
    student_name: str
    student_public_id: str
    total_assessments: int
    overall_average_percentage: Optional[Decimal] = None
    subjects: List[SubjectPerformanceSummary] = []


# ── Assignment Schemas ───────────────────────────────────────────────────────

class AssignmentCreateRequest(BaseModel):
    class_group_id: str
    title: str = Field(..., min_length=1, max_length=400)
    description: Optional[str] = None
    subject: Optional[str] = Field(None, max_length=200)
    due_date: str = Field(..., description="YYYY-MM-DD")
    due_time: Optional[str] = Field("23:59", description="HH:MM")
    max_marks: Optional[Decimal] = Field(None, gt=0, le=1000)
    attachment_title: Optional[str] = Field(None, max_length=255)
    attachment_url: Optional[str] = Field(None, max_length=1024)
    publish: bool = Field(False, description="Set True to publish immediately and notify students")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Assignment title cannot be blank.")
        return s


class AssignmentUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=400)
    description: Optional[str] = None
    subject: Optional[str] = Field(None, max_length=200)
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    max_marks: Optional[Decimal] = Field(None, gt=0, le=1000)
    attachment_title: Optional[str] = None
    attachment_url: Optional[str] = None


class AssignmentSubmissionRequest(BaseModel):
    submission_content: Optional[str] = Field(None, description="Submission answer, notes, or URL")
    attachment_url: Optional[str] = Field(None, max_length=1024)


class AssignmentPersonalCompleteRequest(BaseModel):
    is_completed: bool = Field(..., description="Personal task checkbox completion toggle")


class AssignmentGradeRequest(BaseModel):
    marks_obtained: Decimal = Field(..., ge=0)
    feedback: Optional[str] = None


class AssignmentSubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    assignment_id: str
    student_id: str
    student_name: str
    student_public_id: str
    status: str
    is_completed: bool
    completed_at: Optional[str] = None
    submitted_at: Optional[str] = None
    submission_content: Optional[str] = None
    attachment_url: Optional[str] = None
    marks_obtained: Optional[Decimal] = None
    max_marks: Optional[Decimal] = None
    feedback: Optional[str] = None


class AssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    class_group_id: str
    class_name: str
    title: str
    description: Optional[str] = None
    subject: Optional[str] = None
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    max_marks: Optional[Decimal] = None
    status: str
    is_active: bool
    published_at: Optional[str] = None
    attachment_title: Optional[str] = None
    attachment_url: Optional[str] = None
    created_by_name: Optional[str] = None
    created_at: str
    total_assigned: int = 0
    submitted_count: int = 0
    completed_count: int = 0
    my_submission: Optional[AssignmentSubmissionResponse] = None


class AssignmentCountsResponse(BaseModel):
    total_active: int
    pending_count: int
    submitted_count: int
    completed_count: int
    overdue_count: int

