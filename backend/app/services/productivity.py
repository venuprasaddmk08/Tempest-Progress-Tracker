"""
app/services/productivity.py
────────────────────────────
Service layer for personal to-dos, daily goals, focus study timer,
announcements, and dashboard aggregate summaries & agendas.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.academics import Assignment, AssignmentSubmission, Exam
from app.models.class_group import ClassGroup, ClassMembership, ClassShare
from app.models.communication import (
    Announcement,
    AnnouncementAuditEntry,
    AnnouncementTarget,
    Notification,
    StudySession,
)
from app.models.enums import (
    AnnouncementScope,
    AnnouncementStatus,
    AssignmentStatus,
    ExamStatus,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
    TimerStatus,
    TodoPriority,
    TodoStatus,
)
from app.models.productivity import (
    DailyGoal,
    TimerPreference,
    TimerSession,
    TodoItem,
)
from app.models.timetable import TimetableSlot
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.productivity import (
    AnnouncementAuditResponse,
    AnnouncementCreateRequest,
    AnnouncementResponse,
    AnnouncementRetractRequest,
    AnnouncementUpdateRequest,
    DailyGoalCreateRequest,
    DailyGoalResponse,
    DailyGoalUpdateRequest,
    DashboardAgendaItem,
    DashboardAgendaResponse,
    DashboardTaskSummaryResponse,
    TargetedClassInfo,
    TimerConfigureRequest,
    TimerPauseRequest,
    TimerPreferenceRequest,
    TimerPreferenceResponse,
    TimerSessionResponse,
    TodoCreateRequest,
    TodoResponse,
    TodoUpdateRequest,
)
from app.services.attendance import get_user_display_name

log = logging.getLogger("tempest.productivity")


class ProductivityService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── 1. Personal To-Dos ───────────────────────────────────────────────────

    async def create_todo(self, user: User, req: TodoCreateRequest) -> TodoResponse:
        prio_val = TodoPriority(req.priority.lower()) if req.priority and req.priority.lower() in TodoPriority.__members__ else TodoPriority.medium

        todo = TodoItem(
            user_id=user.id,
            title=req.title.strip(),
            description=req.description,
            due_date=req.due_date,
            priority=prio_val,
            status=TodoStatus.pending,
        )
        self.db.add(todo)
        await self.db.commit()
        await self.db.refresh(todo)
        return self._format_todo(todo)

    async def update_todo(self, user: User, todo_id: str, req: TodoUpdateRequest) -> TodoResponse:
        todo = await self.db.get(TodoItem, todo_id)
        if not todo or todo.user_id != user.id:
            raise HTTPException(status_code=404, detail="Task not found.")

        if req.title is not None:
            todo.title = req.title.strip()
        if req.description is not None:
            todo.description = req.description
        if req.due_date is not None:
            todo.due_date = req.due_date
        if req.priority is not None:
            todo.priority = TodoPriority(req.priority.lower()) if req.priority.lower() in TodoPriority.__members__ else todo.priority

        await self.db.commit()
        await self.db.refresh(todo)
        return self._format_todo(todo)

    async def complete_todo(self, user: User, todo_id: str) -> TodoResponse:
        todo = await self.db.get(TodoItem, todo_id)
        if not todo or todo.user_id != user.id:
            raise HTTPException(status_code=404, detail="Task not found.")

        todo.status = TodoStatus.completed
        todo.completed_at = datetime.now(timezone.utc).isoformat()
        await self.db.commit()
        await self.db.refresh(todo)
        return self._format_todo(todo)

    async def reopen_todo(self, user: User, todo_id: str) -> TodoResponse:
        todo = await self.db.get(TodoItem, todo_id)
        if not todo or todo.user_id != user.id:
            raise HTTPException(status_code=404, detail="Task not found.")

        todo.status = TodoStatus.pending
        todo.completed_at = None
        await self.db.commit()
        await self.db.refresh(todo)
        return self._format_todo(todo)

    async def delete_todo(self, user: User, todo_id: str) -> dict:
        todo = await self.db.get(TodoItem, todo_id)
        if not todo or todo.user_id != user.id:
            raise HTTPException(status_code=404, detail="Task not found.")

        await self.db.delete(todo)
        await self.db.commit()
        return {"id": todo_id, "deleted": True}

    async def list_todos(
        self,
        user: User,
        status: Optional[str] = None,
        status_filter: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[TodoResponse]:
        effective_status = status or status_filter
        stmt = (
            select(TodoItem)
            .where(TodoItem.user_id == user.id)
            .order_by(TodoItem.due_date.asc().nullslast(), TodoItem.created_at.desc())
        )
        if effective_status:
            stmt = stmt.where(TodoItem.status == effective_status)
        if priority:
            stmt = stmt.where(TodoItem.priority == priority)

        stmt = stmt.limit(limit).offset(offset)
        todos = (await self.db.execute(stmt)).scalars().all()
        return [self._format_todo(t) for t in todos]

    def _format_todo(self, t: TodoItem) -> TodoResponse:
        st_val = t.status.value if hasattr(t.status, "value") else str(t.status)
        prio_val = t.priority.value if hasattr(t.priority, "value") else str(t.priority)
        return TodoResponse(
            id=t.id,
            user_id=t.user_id,
            title=t.title,
            description=t.description,
            due_date=t.due_date,
            priority=prio_val,
            status=st_val,
            completed_at=t.completed_at,
            created_at=t.created_at.isoformat() if t.created_at else "",
        )

    # ── 2. Daily Goals (Students) ────────────────────────────────────────────

    async def create_daily_goal(self, student: StudentProfile, req: DailyGoalCreateRequest) -> DailyGoalResponse:
        goal = DailyGoal(
            student_id=student.id,
            goal_date=req.goal_date,
            title=req.title.strip(),
            description=req.description,
            is_completed=False,
        )
        self.db.add(goal)
        await self.db.commit()
        await self.db.refresh(goal)
        return self._format_daily_goal(goal)

    async def update_daily_goal(
        self, student: StudentProfile, goal_id: str, req: DailyGoalUpdateRequest
    ) -> DailyGoalResponse:
        goal = await self.db.get(DailyGoal, goal_id)
        if not goal or goal.student_id != student.id:
            raise HTTPException(status_code=404, detail="Daily goal not found.")

        if req.title is not None:
            goal.title = req.title.strip()
        if req.description is not None:
            goal.description = req.description
        if req.goal_date is not None:
            goal.goal_date = req.goal_date

        await self.db.commit()
        await self.db.refresh(goal)
        return self._format_daily_goal(goal)

    async def complete_daily_goal(self, student: StudentProfile, goal_id: str) -> DailyGoalResponse:
        goal = await self.db.get(DailyGoal, goal_id)
        if not goal or goal.student_id != student.id:
            raise HTTPException(status_code=404, detail="Daily goal not found.")

        goal.is_completed = True
        goal.completed_at = datetime.now(timezone.utc).isoformat()
        await self.db.commit()
        await self.db.refresh(goal)
        return self._format_daily_goal(goal)

    async def reopen_daily_goal(self, student: StudentProfile, goal_id: str) -> DailyGoalResponse:
        goal = await self.db.get(DailyGoal, goal_id)
        if not goal or goal.student_id != student.id:
            raise HTTPException(status_code=404, detail="Daily goal not found.")

        goal.is_completed = False
        goal.completed_at = None
        await self.db.commit()
        await self.db.refresh(goal)
        return self._format_daily_goal(goal)

    async def delete_daily_goal(self, student: StudentProfile, goal_id: str) -> dict:
        goal = await self.db.get(DailyGoal, goal_id)
        if not goal or goal.student_id != student.id:
            raise HTTPException(status_code=404, detail="Daily goal not found.")

        await self.db.delete(goal)
        await self.db.commit()
        return {"id": goal_id, "deleted": True}

    async def list_daily_goals(
        self,
        student: StudentProfile,
        goal_date: Optional[str] = None,
        date: Optional[str] = None,
        is_completed: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[DailyGoalResponse]:
        effective_date = date or goal_date
        stmt = select(DailyGoal).where(DailyGoal.student_id == student.id).order_by(DailyGoal.created_at.desc())
        if effective_date:
            stmt = stmt.where(DailyGoal.goal_date == effective_date)
        if is_completed is not None:
            stmt = stmt.where(DailyGoal.is_completed == is_completed)

        stmt = stmt.limit(limit).offset(offset)
        goals = (await self.db.execute(stmt)).scalars().all()
        return [self._format_daily_goal(g) for g in goals]

    def _format_daily_goal(self, g: DailyGoal) -> DailyGoalResponse:
        return DailyGoalResponse(
            id=g.id,
            student_id=g.student_id,
            goal_date=g.goal_date,
            title=g.title,
            description=g.description,
            is_completed=g.is_completed,
            completed_at=g.completed_at,
            created_at=g.created_at.isoformat() if g.created_at else "",
        )

    # ── 3. Study / Focus Timer ───────────────────────────────────────────────

    async def get_or_create_timer(self, user: User) -> TimerSession:
        """Retrieve active timer session for user, or create a default configured one."""
        stmt = (
            select(TimerSession)
            .where(
                TimerSession.user_id == user.id,
                TimerSession.status.in_([
                    TimerStatus.configured.value,
                    TimerStatus.running.value,
                    TimerStatus.paused.value,
                ]),
            )
            .order_by(TimerSession.created_at.desc())
            .limit(1)
        )
        session = (await self.db.execute(stmt)).scalar_one_or_none()
        if not session:
            # Check user preference for default duration
            pref = await self.get_preferences(user)
            dur_seconds = pref.default_duration_minutes * 60

            session = TimerSession(
                user_id=user.id,
                target_duration_seconds=dur_seconds,
                status=TimerStatus.configured,
                elapsed_seconds=0,
            )
            self.db.add(session)
            await self.db.commit()
            await self.db.refresh(session)
        return session

    async def get_active_timer(self, user: User) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)
        return self._format_timer(session)

    async def configure_timer(self, user: User, req: TimerConfigureRequest) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)

        session.target_duration_seconds = req.target_duration_seconds
        session.subject = req.subject
        session.status = TimerStatus.configured
        session.started_at = None
        session.last_resumed_at = None
        session.paused_at = None
        session.completed_at = None
        session.elapsed_seconds = 0
        session.break_type = None
        session.break_started_at = None
        session.break_duration_seconds = 0

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    async def start_timer(self, user: User) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)
        now_iso = datetime.now(timezone.utc).isoformat()

        # Idempotent: if already running, return current state
        if session.status == TimerStatus.running.value:
            return self._format_timer(session)

        if session.status == TimerStatus.paused.value:
            return await self.resume_timer(user)

        session.status = TimerStatus.running
        session.started_at = now_iso
        session.last_resumed_at = now_iso
        session.paused_at = None

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    async def pause_timer(self, user: User, req: TimerPauseRequest) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        # Idempotent: if already paused, update break type if requested and return
        if session.status == TimerStatus.paused.value:
            if req.break_type and not session.break_type:
                session.break_type = req.break_type
                session.break_started_at = now_iso
                await self.db.commit()
                await self.db.refresh(session)
            return self._format_timer(session)

        if session.status != TimerStatus.running.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot pause timer in state '{session.status}'. Start timer first.",
            )

        # Calculate and accumulate focused time from last_resumed_at to now
        if session.last_resumed_at:
            try:
                resumed_dt = datetime.fromisoformat(session.last_resumed_at)
                run_seconds = int((now - resumed_dt).total_seconds())
                session.elapsed_seconds += max(0, run_seconds)
            except ValueError:
                pass

        session.status = TimerStatus.paused
        session.paused_at = now_iso
        session.last_resumed_at = None

        # Record break metadata if a break is taken
        if req.break_type:
            session.break_type = req.break_type
            session.break_started_at = now_iso

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    async def resume_timer(self, user: User) -> TimerSessionResponse:
        """
        Explicit resume required to resume timer after pause/break.
        Preserves remaining focus time. Does NOT auto-resume.
        """
        session = await self.get_or_create_timer(user)
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        # Idempotent: if already running, return
        if session.status == TimerStatus.running.value:
            return self._format_timer(session)

        if session.status != TimerStatus.paused.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot resume timer in state '{session.status}'. Must be paused first.",
            )

        # If a break was active, accumulate break duration
        if session.break_started_at:
            try:
                break_dt = datetime.fromisoformat(session.break_started_at)
                break_run = int((now - break_dt).total_seconds())
                session.break_duration_seconds += max(0, break_run)
            except ValueError:
                pass
            session.break_started_at = None
            session.break_type = None

        session.status = TimerStatus.running
        session.last_resumed_at = now_iso
        session.paused_at = None

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    async def complete_timer(self, user: User) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        if session.status == TimerStatus.running.value and session.last_resumed_at:
            try:
                resumed_dt = datetime.fromisoformat(session.last_resumed_at)
                run_seconds = int((now - resumed_dt).total_seconds())
                session.elapsed_seconds += max(0, run_seconds)
            except ValueError:
                pass

        session.status = TimerStatus.completed
        session.completed_at = now_iso

        # If user is student, also record finished StudySession
        if user.role == "student" and user.student_profile and session.started_at:
            study = StudySession(
                student_id=user.student_profile.id,
                subject=session.subject,
                started_at=session.started_at,
                ended_at=now_iso,
                duration_seconds=session.elapsed_seconds,
                notes=f"Target: {session.target_duration_seconds // 60}m focus session",
            )
            self.db.add(study)

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    async def reset_timer(self, user: User) -> TimerSessionResponse:
        session = await self.get_or_create_timer(user)
        session.status = TimerStatus.reset
        session.elapsed_seconds = 0
        session.break_duration_seconds = 0
        session.started_at = None
        session.last_resumed_at = None
        session.paused_at = None
        session.break_started_at = None
        session.break_type = None

        await self.db.commit()
        await self.db.refresh(session)
        return self._format_timer(session)

    def _format_timer(self, session: TimerSession) -> TimerSessionResponse:
        now = datetime.now(timezone.utc)
        st_val = session.status.value if hasattr(session.status, "value") else str(session.status)

        total_elapsed = session.elapsed_seconds
        if st_val == "running" and session.last_resumed_at:
            try:
                resumed_dt = datetime.fromisoformat(session.last_resumed_at)
                run_seconds = int((now - resumed_dt).total_seconds())
                total_elapsed += max(0, run_seconds)
            except ValueError:
                pass

        rem_seconds = max(0, session.target_duration_seconds - total_elapsed)

        break_elapsed = session.break_duration_seconds
        is_break_active = False
        if session.break_started_at and st_val == "paused":
            is_break_active = True
            try:
                b_dt = datetime.fromisoformat(session.break_started_at)
                break_elapsed += max(0, int((now - b_dt).total_seconds()))
            except ValueError:
                pass

        return TimerSessionResponse(
            id=session.id,
            user_id=session.user_id,
            subject=session.subject,
            target_duration_seconds=session.target_duration_seconds,
            status=st_val,
            started_at=session.started_at,
            last_resumed_at=session.last_resumed_at,
            paused_at=session.paused_at,
            completed_at=session.completed_at,
            elapsed_seconds=total_elapsed,
            remaining_seconds=rem_seconds,
            break_type=session.break_type,
            break_elapsed_seconds=break_elapsed,
            is_break_active=is_break_active,
        )

    # ── Timer Preferences ───────────────────────────────────────────────────

    async def get_preferences(self, user: User) -> TimerPreferenceResponse:
        stmt = select(TimerPreference).where(TimerPreference.user_id == user.id)
        pref = (await self.db.execute(stmt)).scalar_one_or_none()
        if not pref:
            pref = TimerPreference(
                user_id=user.id,
                default_duration_minutes=25,
                short_break_minutes=5,
                long_break_minutes=10,
                sound_enabled=True,
            )
            self.db.add(pref)
            await self.db.commit()
            await self.db.refresh(pref)
        return TimerPreferenceResponse.model_validate(pref)

    async def update_preferences(self, user: User, req: TimerPreferenceRequest) -> TimerPreferenceResponse:
        stmt = select(TimerPreference).where(TimerPreference.user_id == user.id)
        pref = (await self.db.execute(stmt)).scalar_one_or_none()
        if not pref:
            pref = TimerPreference(user_id=user.id)
            self.db.add(pref)

        pref.default_duration_minutes = req.default_duration_minutes
        pref.short_break_minutes = req.short_break_minutes
        pref.long_break_minutes = req.long_break_minutes
        pref.sound_enabled = req.sound_enabled

        await self.db.commit()
        await self.db.refresh(pref)
        return TimerPreferenceResponse.model_validate(pref)

    # ── 4. Announcements ────────────────────────────────────────────────────

    async def create_announcement(
        self, teacher: TeacherProfile, user: User, req: AnnouncementCreateRequest
    ) -> AnnouncementResponse:
        now_iso = datetime.now(timezone.utc).isoformat()
        scope_val = AnnouncementScope(req.target_scope) if req.target_scope in AnnouncementScope.__members__ else AnnouncementScope.class_specific

        # Validate class targeting permissions
        target_classes: List[ClassGroup] = []
        if scope_val == AnnouncementScope.class_specific:
            if not req.class_group_ids:
                raise HTTPException(
                    status_code=422, detail="At least one target class group must be provided."
                )
            for cid in req.class_group_ids:
                cg = await self._verify_teacher_class_access(teacher.id, cid)
                target_classes.append(cg)

        ann_status = AnnouncementStatus.published if req.publish_now else AnnouncementStatus.draft
        published_at = now_iso if req.publish_now else None

        primary_class_id = req.class_group_ids[0] if (scope_val == AnnouncementScope.class_specific and req.class_group_ids) else None

        ann = Announcement(
            author_id=teacher.id,
            class_group_id=primary_class_id,
            title=req.title.strip(),
            body=req.body.strip(),
            target_scope=scope_val,
            status=ann_status,
            published_at=published_at,
            expires_at=req.expires_at,
            is_pinned=req.is_pinned,
        )
        self.db.add(ann)
        await self.db.flush()

        # Link multi-class targets
        if scope_val == AnnouncementScope.class_specific:
            for cid in req.class_group_ids:
                tgt = AnnouncementTarget(announcement_id=ann.id, class_group_id=cid)
                self.db.add(tgt)

        # Audit entry
        audit = AnnouncementAuditEntry(
            announcement_id=ann.id,
            actor_id=user.id,
            action="created",
            previous_data=None,
            reason="Initial announcement created.",
        )
        self.db.add(audit)

        # Dispatch notifications if published
        if req.publish_now:
            await self._dispatch_announcement_notifications(ann, target_classes)

        await self.db.commit()
        await self.db.refresh(ann)
        return await self._format_announcement(ann)

    async def update_announcement(
        self, teacher: TeacherProfile, user: User, ann_id: str, req: AnnouncementUpdateRequest
    ) -> AnnouncementResponse:
        ann = await self.db.get(Announcement, ann_id)
        if not ann:
            raise HTTPException(status_code=404, detail="Announcement not found.")
        if ann.author_id != teacher.id:
            raise HTTPException(status_code=403, detail="You can only edit announcements you authored.")

        prev_snapshot = json.dumps({"title": ann.title, "body": ann.body, "is_pinned": ann.is_pinned})

        if req.title is not None:
            ann.title = req.title.strip()
        if req.body is not None:
            ann.body = req.body.strip()
        if req.is_pinned is not None:
            ann.is_pinned = req.is_pinned
        if req.expires_at is not None:
            ann.expires_at = req.expires_at

        audit = AnnouncementAuditEntry(
            announcement_id=ann.id,
            actor_id=user.id,
            action="updated",
            previous_data=prev_snapshot,
            reason=req.reason or "Announcement updated by author.",
        )
        self.db.add(audit)

        await self.db.commit()
        await self.db.refresh(ann)
        return await self._format_announcement(ann)

    async def publish_announcement(
        self, teacher: TeacherProfile, user: User, ann_id: str
    ) -> AnnouncementResponse:
        ann = await self.db.get(Announcement, ann_id)
        if not ann:
            raise HTTPException(status_code=404, detail="Announcement not found.")
        if ann.author_id != teacher.id:
            raise HTTPException(status_code=403, detail="You can only publish announcements you authored.")

        now_iso = datetime.now(timezone.utc).isoformat()
        ann.status = AnnouncementStatus.published
        ann.published_at = now_iso

        # Query targets
        stmt_tgts = select(ClassGroup).join(
            AnnouncementTarget, AnnouncementTarget.class_group_id == ClassGroup.id
        ).where(AnnouncementTarget.announcement_id == ann.id)
        target_classes = (await self.db.execute(stmt_tgts)).scalars().all()

        await self._dispatch_announcement_notifications(ann, list(target_classes))

        audit = AnnouncementAuditEntry(
            announcement_id=ann.id,
            actor_id=user.id,
            action="published",
            previous_data=None,
            reason="Announcement published to audience.",
        )
        self.db.add(audit)

        await self.db.commit()
        await self.db.refresh(ann)
        return await self._format_announcement(ann)

    async def retract_announcement(
        self, teacher: TeacherProfile, user: User, ann_id: str, req: AnnouncementRetractRequest
    ) -> AnnouncementResponse:
        ann = await self.db.get(Announcement, ann_id)
        if not ann:
            raise HTTPException(status_code=404, detail="Announcement not found.")
        if ann.author_id != teacher.id:
            raise HTTPException(status_code=403, detail="You can only retract announcements you authored.")

        if not req.reason or not req.reason.strip():
            raise HTTPException(status_code=422, detail="An explicit reason is mandatory to retract an announcement.")

        ann.status = AnnouncementStatus.archived

        audit = AnnouncementAuditEntry(
            announcement_id=ann.id,
            actor_id=user.id,
            action="retracted",
            previous_data=json.dumps({"status": "published"}),
            reason=req.reason.strip(),
        )
        self.db.add(audit)

        await self.db.commit()
        await self.db.refresh(ann)
        return await self._format_announcement(ann)

    async def list_announcements(
        self,
        user: User,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> List[AnnouncementResponse]:
        if user.role == "teacher":
            stmt = (
                select(Announcement)
                .where(Announcement.author_id == user.teacher_profile.id)
                .order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())
            )
            if status_filter:
                stmt = stmt.where(Announcement.status == status_filter)
            elif not include_archived:
                stmt = stmt.where(Announcement.status != AnnouncementStatus.archived.value)
        else:
            # Student: only sees published announcements applicable to their active enrolled classes
            sid = user.student_profile.id
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == sid,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()

            # Target scope matches either all_students (via any class author) OR specific targeted class
            # Subquery for announcements targeting one of the student's classes
            stmt_targeted_ann_ids = select(AnnouncementTarget.announcement_id).where(
                AnnouncementTarget.class_group_id.in_(enrolled_ids)
            )

            status_cond = (
                Announcement.status.in_([AnnouncementStatus.published.value, AnnouncementStatus.archived.value])
                if include_archived
                else (Announcement.status == AnnouncementStatus.published.value)
            )

            stmt = (
                select(Announcement)
                .where(
                    status_cond,
                    or_(
                        Announcement.target_scope == AnnouncementScope.all_students.value,
                        Announcement.class_group_id.in_(enrolled_ids),
                        Announcement.id.in_(stmt_targeted_ann_ids),
                    ),
                )
                .order_by(Announcement.is_pinned.desc(), Announcement.published_at.desc())
            )

        stmt = stmt.limit(limit).offset(offset)
        anns = (await self.db.execute(stmt)).scalars().all()
        return [await self._format_announcement(a) for a in anns]

    async def _verify_teacher_class_access(self, teacher_id: str, class_id: str) -> ClassGroup:
        stmt = (
            select(ClassGroup)
            .where(ClassGroup.id == class_id)
            .options(selectinload(ClassGroup.shared_access))
        )
        cg = (await self.db.execute(stmt)).scalar_one_or_none()
        if not cg:
            raise HTTPException(status_code=404, detail=f"Class group {class_id} not found.")

        if cg.owner_id == teacher_id:
            return cg

        for share in cg.shared_access:
            if (
                share.shared_with_id == teacher_id
                and share.status == ShareStatus.accepted
                and share.permission in (SharePermission.manage_roster, SharePermission.full_access)
            ):
                return cg

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You do not have permission to publish announcements to class '{cg.name}'.",
        )

    async def _dispatch_announcement_notifications(
        self, ann: Announcement, target_classes: List[ClassGroup]
    ):
        recipient_user_ids: Set[str] = set()

        if ann.target_scope == AnnouncementScope.all_students:
            # Query all active students in any class owned or shared by author
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == ann.author_id)
            class_ids = (await self.db.execute(stmt_owned)).scalars().all()
            stmt_students = select(StudentProfile.user_id).join(
                ClassMembership, ClassMembership.student_id == StudentProfile.id
            ).where(
                ClassMembership.class_group_id.in_(class_ids),
                ClassMembership.status == MembershipStatus.active,
            )
            uids = (await self.db.execute(stmt_students)).scalars().all()
            recipient_user_ids.update(u for u in uids if u)
        else:
            class_ids = [c.id for c in target_classes]
            if ann.class_group_id and ann.class_group_id not in class_ids:
                class_ids.append(ann.class_group_id)

            if class_ids:
                stmt_students = select(StudentProfile.user_id).join(
                    ClassMembership, ClassMembership.student_id == StudentProfile.id
                ).where(
                    ClassMembership.class_group_id.in_(class_ids),
                    ClassMembership.status == MembershipStatus.active,
                )
                uids = (await self.db.execute(stmt_students)).scalars().all()
                recipient_user_ids.update(u for u in uids if u)

        for uid in recipient_user_ids:
            self.db.add(
                Notification(
                    recipient_id=uid,
                    category=NotificationCategory.announcement,
                    title=f"Announcement: {ann.title}",
                    body=ann.body[:150] + ("..." if len(ann.body) > 150 else ""),
                    action_reference=f"announcement:{ann.id}",
                )
            )

    async def _format_announcement(self, ann: Announcement) -> AnnouncementResponse:
        author = await self.db.get(TeacherProfile, ann.author_id)
        st_val = ann.status.value if hasattr(ann.status, "value") else str(ann.status)
        scope_val = ann.target_scope.value if hasattr(ann.target_scope, "value") else str(ann.target_scope)

        # Targets
        stmt_tgts = select(ClassGroup).join(
            AnnouncementTarget, AnnouncementTarget.class_group_id == ClassGroup.id
        ).where(AnnouncementTarget.announcement_id == ann.id)
        target_classes = (await self.db.execute(stmt_tgts)).scalars().all()

        targeted_info = [
            TargetedClassInfo(class_id=c.id, class_name=c.name, subject=c.subject)
            for c in target_classes
        ]
        if not targeted_info and ann.class_group_id:
            cg = await self.db.get(ClassGroup, ann.class_group_id)
            if cg:
                targeted_info.append(TargetedClassInfo(class_id=cg.id, class_name=cg.name, subject=cg.subject))

        # Audits
        stmt_audits = (
            select(AnnouncementAuditEntry)
            .where(AnnouncementAuditEntry.announcement_id == ann.id)
            .options(joinedload(AnnouncementAuditEntry.actor).joinedload(User.teacher_profile))
            .order_by(AnnouncementAuditEntry.created_at.asc())
        )
        audits = (await self.db.execute(stmt_audits)).scalars().all()
        audit_responses = [
            AnnouncementAuditResponse(
                id=a.id,
                announcement_id=a.announcement_id,
                actor_id=a.actor_id,
                actor_name=get_user_display_name(a.actor) if a.actor else "System",
                action=a.action,
                previous_data=a.previous_data,
                reason=a.reason,
                created_at=a.created_at.isoformat() if a.created_at else "",
            )
            for a in audits
        ]

        return AnnouncementResponse(
            id=ann.id,
            author_id=ann.author_id,
            author_name=author.full_name if author else "",
            title=ann.title,
            body=ann.body,
            target_scope=scope_val,
            targeted_classes=targeted_info,
            is_pinned=ann.is_pinned,
            status=st_val,
            published_at=ann.published_at,
            expires_at=ann.expires_at,
            created_at=ann.created_at.isoformat() if ann.created_at else "",
            audit_history=audit_responses,
        )

    # ── 5. Dashboard Task Summaries & Next-7-Day Agenda ──────────────────────

    async def get_dashboard_summary(self, user: User) -> DashboardTaskSummaryResponse:
        """Read-only aggregate metrics derived directly from canonical records."""
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")

        # 1. Personal to-dos for both roles
        stmt_pending_todos = select(func.count(TodoItem.id)).where(
            TodoItem.user_id == user.id, TodoItem.status == TodoStatus.pending.value
        )
        pending_todos = (await self.db.execute(stmt_pending_todos)).scalar() or 0

        stmt_comp_todos = select(func.count(TodoItem.id)).where(
            TodoItem.user_id == user.id, TodoItem.status == TodoStatus.completed.value
        )
        comp_todos = (await self.db.execute(stmt_comp_todos)).scalar() or 0

        if user.role == "student":
            sid = user.student_profile.id
            # Daily goals
            stmt_incomp_goals = select(func.count(DailyGoal.id)).where(
                DailyGoal.student_id == sid,
                DailyGoal.goal_date == today,
                DailyGoal.is_completed == False,
            )
            incomp_goals = (await self.db.execute(stmt_incomp_goals)).scalar() or 0

            stmt_comp_goals = select(func.count(DailyGoal.id)).where(
                DailyGoal.student_id == sid,
                DailyGoal.goal_date == today,
                DailyGoal.is_completed == True,
            )
            comp_goals = (await self.db.execute(stmt_comp_goals)).scalar() or 0

            # Pending assignments across enrolled classes
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == sid,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()

            stmt_pending_assign = (
                select(func.count(Assignment.id))
                .outerjoin(
                    AssignmentSubmission,
                    (AssignmentSubmission.assignment_id == Assignment.id)
                    & (AssignmentSubmission.student_id == sid),
                )
                .where(
                    Assignment.class_group_id.in_(enrolled_ids),
                    Assignment.status == "published",
                    Assignment.is_active == True,
                    or_(
                        AssignmentSubmission.id.is_(None),
                        (AssignmentSubmission.status == AssignmentStatus.pending.value)
                        & (AssignmentSubmission.is_completed == False),
                    ),
                )
            )
            pending_assign = (await self.db.execute(stmt_pending_assign)).scalar() or 0

            # Upcoming exams count
            stmt_upcoming_exams = select(func.count(Exam.id)).where(
                Exam.class_group_id.in_(enrolled_ids),
                Exam.status == ExamStatus.published.value,
                Exam.exam_date >= today,
            )
            upcoming_exams = (await self.db.execute(stmt_upcoming_exams)).scalar() or 0

            return DashboardTaskSummaryResponse(
                role="student",
                pending_todos_count=pending_todos,
                completed_todos_count=comp_todos,
                incomplete_daily_goals_count=incomp_goals,
                completed_daily_goals_count=comp_goals,
                pending_assignments_count=pending_assign,
                upcoming_exams_count=upcoming_exams,
            )
        else:
            # Teacher
            tid = user.teacher_profile.id
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == tid)
            owned_ids = (await self.db.execute(stmt_owned)).scalars().all()

            # Submissions pending grading
            stmt_pending_grading = (
                select(func.count(AssignmentSubmission.id))
                .join(Assignment, Assignment.id == AssignmentSubmission.assignment_id)
                .where(
                    Assignment.class_group_id.in_(owned_ids),
                    AssignmentSubmission.status.in_([AssignmentStatus.submitted.value, AssignmentStatus.late_submitted.value]),
                    AssignmentSubmission.marks_obtained.is_(None),
                )
            )
            pending_grading = (await self.db.execute(stmt_pending_grading)).scalar() or 0

            stmt_exams = select(func.count(Exam.id)).where(
                Exam.class_group_id.in_(owned_ids),
                Exam.exam_date >= today,
            )
            upcoming_exams = (await self.db.execute(stmt_exams)).scalar() or 0

            return DashboardTaskSummaryResponse(
                role="teacher",
                pending_todos_count=pending_todos,
                completed_todos_count=comp_todos,
                assignments_pending_grading_count=pending_grading,
                classes_count=len(owned_ids),
                upcoming_exams_count=upcoming_exams,
            )

    async def get_dashboard_agenda(self, user: User) -> DashboardAgendaResponse:
        """
        Next-7-day agenda data derived from canonical timetable slots, exams, and assignments.
        """
        now = datetime.now(timezone.utc)
        start_date = now.strftime("%Y-%m-%d")
        end_date = (now + timedelta(days=6)).strftime("%Y-%m-%d")

        dates: List[Tuple[str, str]] = []  # (YYYY-MM-DD, day_of_week)
        for i in range(7):
            d = now + timedelta(days=i)
            dates.append((d.strftime("%Y-%m-%d"), d.strftime("%A").lower()))

        items: List[DashboardAgendaItem] = []

        if user.role == "teacher":
            tid = user.teacher_profile.id
            stmt_owned = select(ClassGroup).where(ClassGroup.owner_id == tid)
            classes = (await self.db.execute(stmt_owned)).scalars().all()
            class_map = {c.id: c for c in classes}
            class_ids = list(class_map.keys())

            if class_ids:
                # 1. Weekly timetable slots mapped to 7 days
                stmt_slots = (
                    select(TimetableSlot)
                    .where(
                        TimetableSlot.class_group_id.in_(class_ids),
                        TimetableSlot.deleted_at.is_(None),
                    )
                    .order_by(TimetableSlot.start_time.asc())
                )
                slots = (await self.db.execute(stmt_slots)).scalars().all()

                for cal_date, day_name in dates:
                    for s in slots:
                        slot_day = s.day_of_week.value if hasattr(s.day_of_week, "value") else str(s.day_of_week)
                        if slot_day.lower() == day_name:
                            cg = class_map.get(s.class_group_id)
                            items.append(
                                DashboardAgendaItem(
                                    item_type="class",
                                    date=cal_date,
                                    start_time=s.start_time,
                                    end_time=s.end_time,
                                    title=f"Class: {cg.name if cg else 'Class'}",
                                    subject=s.subject or (cg.subject if cg else None),
                                    class_name=cg.name if cg else "",
                                    venue=s.room,
                                    status="scheduled",
                                )
                            )

                # 2. Upcoming exams in the 7 days
                stmt_exams = (
                    select(Exam)
                    .where(
                        Exam.class_group_id.in_(class_ids),
                        Exam.exam_date >= start_date,
                        Exam.exam_date <= end_date,
                    )
                    .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
                )
                exams = (await self.db.execute(stmt_exams)).scalars().all()
                for e in exams:
                    cg = class_map.get(e.class_group_id)
                    items.append(
                        DashboardAgendaItem(
                            item_type="exam",
                            date=e.exam_date or "",
                            start_time=e.start_time,
                            end_time=e.end_time,
                            title=f"Exam: {e.name}",
                            subject=e.subject,
                            class_name=cg.name if cg else "",
                            venue=e.venue,
                            status=e.status.value if hasattr(e.status, "value") else str(e.status),
                        )
                    )

                # 3. Assignments due in the next 7 days for teacher's classes
                stmt_assigns = (
                    select(Assignment)
                    .where(
                        Assignment.class_group_id.in_(class_ids),
                        Assignment.status == "published",
                        Assignment.is_active == True,
                        Assignment.due_date >= start_date,
                        Assignment.due_date <= end_date,
                    )
                    .order_by(Assignment.due_date.asc())
                )
                assigns = (await self.db.execute(stmt_assigns)).scalars().all()
                for a in assigns:
                    cg = class_map.get(a.class_group_id)
                    items.append(
                        DashboardAgendaItem(
                            item_type="assignment",
                            date=a.due_date or "",
                            start_time=None,
                            end_time=a.due_time,
                            title=f"Assignment Due: {a.title}",
                            subject=a.subject or (cg.subject if cg else None),
                            class_name=cg.name if cg else "",
                            status="active",
                        )
                    )
        else:
            # Student view
            sid = user.student_profile.id
            stmt_enrolled = (
                select(ClassGroup)
                .join(ClassMembership, ClassMembership.class_group_id == ClassGroup.id)
                .where(
                    ClassMembership.student_id == sid,
                    ClassMembership.status == MembershipStatus.active,
                )
            )
            classes = (await self.db.execute(stmt_enrolled)).scalars().all()
            class_map = {c.id: c for c in classes}
            class_ids = list(class_map.keys())

            if class_ids:
                # 1. Weekly timetable slots mapped to 7 days
                stmt_slots = (
                    select(TimetableSlot)
                    .where(
                        TimetableSlot.class_group_id.in_(class_ids),
                        TimetableSlot.deleted_at.is_(None),
                    )
                    .order_by(TimetableSlot.start_time.asc())
                )
                slots = (await self.db.execute(stmt_slots)).scalars().all()

                for cal_date, day_name in dates:
                    for s in slots:
                        slot_day = s.day_of_week.value if hasattr(s.day_of_week, "value") else str(s.day_of_week)
                        if slot_day.lower() == day_name:
                            cg = class_map.get(s.class_group_id)
                            items.append(
                                DashboardAgendaItem(
                                    item_type="class",
                                    date=cal_date,
                                    start_time=s.start_time,
                                    end_time=s.end_time,
                                    title=f"Class: {cg.name if cg else 'Class'}",
                                    subject=s.subject or (cg.subject if cg else None),
                                    class_name=cg.name if cg else "",
                                    venue=s.room,
                                    status="scheduled",
                                )
                            )

                # 2. Upcoming published exams
                stmt_exams = (
                    select(Exam)
                    .where(
                        Exam.class_group_id.in_(class_ids),
                        Exam.status == ExamStatus.published.value,
                        Exam.exam_date >= start_date,
                        Exam.exam_date <= end_date,
                    )
                    .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
                )
                exams = (await self.db.execute(stmt_exams)).scalars().all()
                for e in exams:
                    cg = class_map.get(e.class_group_id)
                    items.append(
                        DashboardAgendaItem(
                            item_type="exam",
                            date=e.exam_date or "",
                            start_time=e.start_time,
                            end_time=e.end_time,
                            title=f"Exam: {e.name}",
                            subject=e.subject,
                            class_name=cg.name if cg else "",
                            venue=e.venue,
                            status="published",
                        )
                    )

                # 3. Assignments due in the next 7 days
                stmt_assigns = (
                    select(Assignment)
                    .where(
                        Assignment.class_group_id.in_(class_ids),
                        Assignment.status == "published",
                        Assignment.is_active == True,
                        Assignment.due_date >= start_date,
                        Assignment.due_date <= end_date,
                    )
                    .order_by(Assignment.due_date.asc())
                )
                assigns = (await self.db.execute(stmt_assigns)).scalars().all()
                for a in assigns:
                    cg = class_map.get(a.class_group_id)
                    items.append(
                        DashboardAgendaItem(
                            item_type="assignment",
                            date=a.due_date or "",
                            start_time=None,
                            end_time=a.due_time or "23:59",
                            title=f"Assignment Due: {a.title}",
                            subject=a.subject,
                            class_name=cg.name if cg else "",
                            status="due",
                        )
                    )

        # Sort all items chronologically by date and start_time
        items.sort(key=lambda it: (it.date, it.start_time or "00:00"))

        return DashboardAgendaResponse(
            start_date=start_date,
            end_date=end_date,
            total_items=len(items),
            items=items,
        )
