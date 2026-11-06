"""
app/schemas/productivity.py
───────────────────────────
Pydantic v2 schemas for personal to-do items, daily goals,
focus timer sessions, preferences, announcements, and dashboard summaries.
"""
from __future__ import annotations

from datetime import date as _date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ── Personal To-Do Schemas ───────────────────────────────────────────────────

class TodoCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=400)
    description: Optional[str] = None
    due_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    priority: Optional[str] = Field("medium", description="low, medium, high, urgent")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Task title cannot be empty.")
        return s


class TodoUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=400)
    description: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = None


class TodoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    due_date: Optional[str] = None
    priority: str
    status: str
    completed_at: Optional[str] = None
    created_at: str


# ── Daily Goal Schemas ───────────────────────────────────────────────────────

class DailyGoalCreateRequest(BaseModel):
    goal_date: Optional[str] = Field(None, description="YYYY-MM-DD — defaults to today if omitted")
    title: str = Field(..., min_length=1, max_length=400)
    description: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Goal title cannot be empty.")
        return s

    @model_validator(mode="after")
    def set_default_date(self) -> "DailyGoalCreateRequest":
        if not self.goal_date:
            self.goal_date = _date.today().isoformat()
        return self


class DailyGoalUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=400)
    description: Optional[str] = None
    goal_date: Optional[str] = None


class DailyGoalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    student_id: str
    goal_date: str
    title: str
    description: Optional[str] = None
    is_completed: bool
    completed_at: Optional[str] = None
    created_at: str


# ── Study Timer Schemas ──────────────────────────────────────────────────────

class TimerConfigureRequest(BaseModel):
    target_duration_seconds: int = Field(
        1500, ge=60, le=28800, description="Duration in seconds (e.g. 1500 = 25m, default Pomodoro)"
    )
    subject: Optional[str] = Field(None, max_length=200)


class TimerPauseRequest(BaseModel):
    break_type: Optional[str] = Field(
        None, description="'short_5min', 'long_10min', or 'custom'"
    )


class TimerPreferenceRequest(BaseModel):
    default_duration_minutes: int = Field(25, ge=1, le=180)
    short_break_minutes: int = Field(5, ge=1, le=60)
    long_break_minutes: int = Field(10, ge=1, le=60)
    sound_enabled: bool = True


class TimerPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    default_duration_minutes: int
    short_break_minutes: int
    long_break_minutes: int
    sound_enabled: bool


class TimerSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    subject: Optional[str] = None
    target_duration_seconds: int
    status: str
    started_at: Optional[str] = None
    last_resumed_at: Optional[str] = None
    paused_at: Optional[str] = None
    completed_at: Optional[str] = None
    elapsed_seconds: int
    remaining_seconds: int
    break_type: Optional[str] = None
    break_elapsed_seconds: int = 0
    is_break_active: bool = False


# ── Announcement Schemas ────────────────────────────────────────────────────

class AnnouncementCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=400)
    body: str = Field(..., min_length=1)
    target_scope: str = Field(
        "class_specific", description="'all_students' or 'class_specific'"
    )
    class_group_ids: List[str] = Field(
        default=[], description="Required if target_scope is 'class_specific'"
    )
    is_pinned: bool = False
    expires_at: Optional[str] = None
    publish_now: bool = Field(False, description="Whether to publish immediately or save as draft")
    publish: Optional[bool] = Field(None, description="Alias for publish_now")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Title cannot be blank.")
        return s

    def model_post_init(self, __context: Any) -> None:
        if self.publish is not None:
            self.publish_now = self.publish or self.publish_now


class AnnouncementUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=400)
    body: Optional[str] = Field(None, min_length=1)
    class_group_ids: Optional[List[str]] = None
    is_pinned: Optional[bool] = None
    expires_at: Optional[str] = None
    reason: Optional[str] = Field(None, description="Audit reason for update")


class AnnouncementRetractRequest(BaseModel):
    reason: str = Field(..., min_length=1, description="Mandatory reason for retracting announcement")


class AnnouncementAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    announcement_id: str
    actor_id: Optional[str] = None
    actor_name: str = "System"
    action: str
    previous_data: Optional[str] = None
    reason: Optional[str] = None
    created_at: str


class TargetedClassInfo(BaseModel):
    class_id: str
    class_name: str
    subject: Optional[str] = None


class AnnouncementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    author_id: str
    author_name: str
    title: str
    body: str
    target_scope: str
    targeted_classes: List[TargetedClassInfo] = []
    is_pinned: bool
    status: str
    published_at: Optional[str] = None
    expires_at: Optional[str] = None
    created_at: str
    audit_history: List[AnnouncementAuditResponse] = []


# ── Dashboard & Agenda Schemas ──────────────────────────────────────────────

class DashboardTaskSummaryResponse(BaseModel):
    role: str
    pending_todos_count: int = 0
    completed_todos_count: int = 0
    # Student specific
    incomplete_daily_goals_count: int = 0
    completed_daily_goals_count: int = 0
    pending_assignments_count: int = 0
    # Teacher specific
    assignments_pending_grading_count: int = 0
    classes_count: int = 0
    upcoming_exams_count: int = 0


class DashboardAgendaItem(BaseModel):
    item_type: str = Field(..., description="'class', 'exam', or 'assignment'")
    date: str = Field(..., description="YYYY-MM-DD")
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    title: str
    subject: Optional[str] = None
    class_name: Optional[str] = None
    venue: Optional[str] = None
    status: Optional[str] = None
    extra_info: Optional[str] = None


class DashboardAgendaResponse(BaseModel):
    start_date: str
    end_date: str
    total_items: int
    items: List[DashboardAgendaItem]
