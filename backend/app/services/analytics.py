"""
app/services/analytics.py
─────────────────────────
Phase 11 analytics and read-optimized dashboard aggregation service:
  - Attendance shortage calculator with scenario projection and mathematical invariants
  - Student dashboard with date context, no-class-membership handling, agenda, streak, calendar
  - Teacher dashboard with cross-class performance summaries, below-80 student alerts, trends
  - Class-level performance analytics with date filters and strict permission checks
  - Authorized individual student academic and attendance overview
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.academics import (
    Assignment,
    AssignmentState,
    AssignmentStatus,
    AssignmentSubmission,
    Exam,
    ExamMark,
    ExamStatus,
)
from app.models.attendance import (
    AbsenceNotice,
    AttendanceRecord,
    AttendanceSession,
    LeaveRequest,
)
from app.models.class_group import (
    ClassGroup,
    ClassMembership,
    ClassShare,
)
from app.models.communication import (
    Announcement,
    AnnouncementScope,
    AnnouncementStatus,
    AnnouncementTarget,
    Notification,
)
from app.models.enums import (
    AttendanceState,
    InvitationStatus,
    LeaveStatus,
    SharePermission,
    ShareStatus,
    TodoStatus,
    UserRole,
)
from app.models.productivity import DailyGoal, TodoItem
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.analytics import (
    AttendanceCalculatorRequest,
    AttendanceCalculatorResponse,
    AttendanceTrendPoint,
    Below80WarningSummary,
    CalendarDaySummary,
    ClassPerformanceDetailResponse,
    ClassPerformanceSummaryItem,
    StudentBelowThresholdItem,
    StudentDashboardResponse,
    StudentOverviewResponse,
    SubjectAttendanceSummary,
    TeacherDashboardResponse,
)
from app.services.academics import AcademicService
from app.services.productivity import ProductivityService


class AnalyticsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ─────────────────────────────────────────────────────────
    # 1. Attendance Shortage Calculator
    # ─────────────────────────────────────────────────────────

    async def calculate_attendance_shortage(
        self, student: StudentProfile, req: AttendanceCalculatorRequest
    ) -> AttendanceCalculatorResponse:
        """
        Computes scenario projections for a student's attendance.
        Projected % = (P + A) / (C + F) * 100.
        Min consecutive classes to reach 80%: x >= 4*C - 5*P.
        Validates mathematical constraints and derives persisted counts when omitted.
        """
        # Validation: future attended cannot exceed future classes
        if req.future_attended > req.future_classes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Planned future attended count cannot exceed planned future classes count.",
            )

        # 1. Determine base conducted (C) and attended (P)
        if req.current_conducted_override is not None:
            c = req.current_conducted_override
            p = req.current_attended_override or 0
            if p > c:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Attended classes cannot exceed conducted classes.",
                )
            subj_name = req.subject or "Simulated Subject"
        else:
            # Query persisted records for student
            stmt = (
                select(AttendanceRecord)
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(
                    AttendanceRecord.student_id == student.id,
                    AttendanceRecord.deleted_at.is_(None),
                )
            )
            if req.class_group_id:
                stmt = stmt.where(AttendanceSession.class_group_id == req.class_group_id)
            if req.subject:
                stmt = stmt.where(AttendanceSession.subject == req.subject)

            records = (await self.db.execute(stmt)).scalars().all()
            c = len(records)
            p = sum(
                1
                for r in records
                if r.state in (AttendanceState.present, AttendanceState.late, "present", "late")
            )
            subj_name = req.subject or (records[0].session.subject if records else "Overall Attendance")

        # 2. Current metrics
        current_pct = round((p / c * 100), 2) if c > 0 else 100.0
        current_is_below_80 = current_pct < 80.0 and c > 0

        # 3. Projected metrics under scenario (F future classes, A future attended)
        proj_c = c + req.future_classes
        proj_p = p + req.future_attended
        proj_pct = round((proj_p / proj_c * 100), 2) if proj_c > 0 else 100.0
        reaches_80 = proj_pct >= 80.0

        # 4. Minimum consecutive fully-attended classes required to reach 80%
        # Formula: (P + x) / (C + x) >= 0.8 <=> 5(P + x) >= 4(C + x) <=> x >= 4C - 5P
        if c == 0 or (4 * c - 5 * p) <= 0:
            min_consecutive = 0
        else:
            min_consecutive = int(math.ceil(4 * c - 5 * p))

        # Check feasibility within future limit if future_classes was specified
        if min_consecutive == 0:
            is_achievable_within_limit = True
        elif req.future_classes > 0:
            is_achievable_within_limit = min_consecutive <= req.future_classes
        else:
            # No future class limit specified -> achievable as long as classes can continue
            is_achievable_within_limit = True

        assumptions = {
            "formula_projected_percentage": "(current_attended + future_attended) / (current_conducted + future_classes) * 100",
            "threshold_percentage": 80.0,
            "formula_min_consecutive_needed": "max(0, 4 * C - 5 * P)",
            "conducted_classes_rule": "Includes only eligible conducted sessions where attendance was recorded.",
            "weighted_values": {"present": 1.0, "late": 1.0, "absent": 0.0, "excused": 0.0},
        }

        return AttendanceCalculatorResponse(
            subject=subj_name,
            class_group_id=req.class_group_id,
            current_conducted=c,
            current_attended=p,
            current_percentage=current_pct,
            current_is_below_80=current_is_below_80,
            future_classes=req.future_classes,
            future_attended=req.future_attended,
            projected_conducted=proj_c,
            projected_attended=proj_p,
            projected_percentage=proj_pct,
            reaches_80_threshold=reaches_80,
            min_consecutive_needed_to_reach_80=min_consecutive,
            is_achievable_within_future_limit=is_achievable_within_limit,
            assumptions=assumptions,
        )

    # ─────────────────────────────────────────────────────────
    # 2. Student Dashboard
    # ─────────────────────────────────────────────────────────

    async def get_student_dashboard(
        self, student: StudentProfile, user: User
    ) -> StudentDashboardResponse:
        """Read-optimized consolidated dashboard for student role."""
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")

        # 1. Class membership status
        stmt_mem = select(ClassMembership).where(
            ClassMembership.student_id == student.id,
            ClassMembership.is_active == True,  # noqa: E712
            ClassMembership.deleted_at.is_(None),
        )
        memberships = (await self.db.execute(stmt_mem)).scalars().all()
        has_membership = len(memberships) > 0
        enrolled_class_ids = [m.class_group_id for m in memberships]

        # 2. Unread notifications
        stmt_unread = select(func.count(Notification.id)).where(
            Notification.recipient_id == user.id,
            Notification.is_read == False,  # noqa: E712
            Notification.deleted_at.is_(None),
        )
        unread_count = (await self.db.execute(stmt_unread)).scalar() or 0

        # 3. Daily Goals
        stmt_incomp_goals = select(func.count(DailyGoal.id)).where(
            DailyGoal.student_id == student.id,
            DailyGoal.goal_date == today,
            DailyGoal.is_completed == False,  # noqa: E712
            DailyGoal.deleted_at.is_(None),
        )
        incomp_goals = (await self.db.execute(stmt_incomp_goals)).scalar() or 0

        stmt_comp_goals = select(func.count(DailyGoal.id)).where(
            DailyGoal.student_id == student.id,
            DailyGoal.goal_date == today,
            DailyGoal.is_completed == True,  # noqa: E712
            DailyGoal.deleted_at.is_(None),
        )
        comp_goals = (await self.db.execute(stmt_comp_goals)).scalar() or 0

        # 4. Pending todos
        stmt_todos = select(func.count(TodoItem.id)).where(
            TodoItem.user_id == user.id,
            TodoItem.status == TodoStatus.pending,
            TodoItem.deleted_at.is_(None),
        )
        pending_todos = (await self.db.execute(stmt_todos)).scalar() or 0

        # 5. Next 7 days agenda
        prod_service = ProductivityService(self.db)
        agenda_data = await prod_service.get_dashboard_agenda(user)
        agenda_items = [item.model_dump() for item in agenda_data.items]

        # Handle explicit 'no-class-membership' state
        if not has_membership:
            return StudentDashboardResponse(
                date_context=today,
                has_class_membership=False,
                membership_status="no_classes",
                enrolled_classes_count=0,
                overall_attendance_percentage=100.0,
                total_conducted_classes=0,
                total_attended_classes=0,
                subject_attendance=[],
                below_80_warnings=[],
                attendance_streak=0,
                next_7_days_agenda=agenda_items,
                monthly_calendar_summary=[],
                upcoming_exams=[],
                pending_assignments=[],
                recent_announcements=[],
                unread_notifications_count=unread_count,
                incomplete_daily_goals_count=incomp_goals,
                completed_daily_goals_count=comp_goals,
                pending_todos_count=pending_todos,
            )

        # 6. Attendance records and breakdown
        stmt_records = (
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .join(ClassGroup, AttendanceSession.class_group_id == ClassGroup.id)
            .where(
                AttendanceRecord.student_id == student.id,
                AttendanceRecord.deleted_at.is_(None),
            )
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group)
            )
        )
        records = (await self.db.execute(stmt_records)).scalars().all()

        subject_map: Dict[str, Dict[str, int]] = {}
        date_records: Dict[str, List[AttendanceRecord]] = {}

        total_conducted = len(records)
        total_attended = 0

        for r in records:
            subj = r.session.subject or r.session.class_group.subject or "Class"
            if subj not in subject_map:
                subject_map[subj] = {"conducted": 0, "attended": 0, "absent": 0, "excused": 0}

            st = r.state.value if hasattr(r.state, "value") else str(r.state)
            subject_map[subj]["conducted"] += 1
            if st in ("present", "late"):
                subject_map[subj]["attended"] += 1
                total_attended += 1
            elif st == "absent":
                subject_map[subj]["absent"] += 1
            elif st == "excused":
                subject_map[subj]["excused"] += 1

            sdate = r.session.session_date
            date_records.setdefault(sdate, []).append(r)

        overall_pct = round((total_attended / total_conducted * 100), 2) if total_conducted > 0 else 100.0

        subject_summaries: List[SubjectAttendanceSummary] = []
        warnings: List[Below80WarningSummary] = []

        for sname, counts in sorted(subject_map.items()):
            cond = counts["conducted"]
            att = counts["attended"]
            pct = round((att / cond * 100), 2) if cond > 0 else 100.0
            is_below = pct < 80.0 and cond > 0
            shortage = max(0, int(math.ceil(4 * cond - 5 * att)))

            subject_summaries.append(
                SubjectAttendanceSummary(
                    subject=sname,
                    conducted_classes=cond,
                    attended_classes=att,
                    absent_classes=counts["absent"],
                    excused_classes=counts["excused"],
                    percentage=pct,
                    is_below_80=is_below,
                    shortage_classes=shortage,
                )
            )
            if is_below:
                warnings.append(
                    Below80WarningSummary(
                        subject=sname,
                        percentage=pct,
                        conducted_classes=cond,
                        attended_classes=att,
                        shortage_classes=shortage,
                        message=(
                            f"Attendance in {sname} is {pct}% (below 80%). "
                            f"You need {shortage} consecutive attended class{'es' if shortage != 1 else ''} to restore 80%."
                        ),
                    )
                )

        # 7. Attendance streak (consecutive session days with zero absences)
        sorted_dates = sorted(date_records.keys(), reverse=True)
        streak = 0
        for sdate in sorted_dates:
            day_records = date_records[sdate]
            had_absence = any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) == "absent"
                for r in day_records
            )
            if had_absence:
                break
            streak += 1

        # 8. Monthly calendar summary
        cal_summary: List[CalendarDaySummary] = []
        for sdate in sorted(date_records.keys()):
            d_recs = date_records[sdate]
            has_abs = any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) == "absent"
                for r in d_recs
            )
            has_pres = any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) in ("present", "late")
                for r in d_recs
            )
            if has_abs and has_pres:
                status_str = "mixed"
            elif has_abs:
                status_str = "absent"
            else:
                status_str = "present"

            cal_summary.append(
                CalendarDaySummary(date=sdate, status=status_str, sessions_count=len(d_recs))
            )

        # 9. Upcoming exams (next 14 days)
        stmt_exams = (
            select(Exam)
            .where(
                Exam.class_group_id.in_(enrolled_class_ids),
                Exam.status == ExamStatus.published,
                Exam.exam_date >= today,
                Exam.deleted_at.is_(None),
            )
            .order_by(Exam.exam_date.asc())
            .limit(5)
        )
        exams = (await self.db.execute(stmt_exams)).scalars().all()
        upcoming_exams_list = [
            {
                "id": e.id,
                "name": e.name,
                "exam_date": e.exam_date,
                "start_time": e.start_time,
                "max_marks": float(e.max_marks),
            }
            for e in exams
        ]

        # 10. Pending assignments
        stmt_asgn = (
            select(Assignment)
            .outerjoin(
                AssignmentSubmission,
                (AssignmentSubmission.assignment_id == Assignment.id)
                & (AssignmentSubmission.student_id == student.id),
            )
            .where(
                Assignment.class_group_id.in_(enrolled_class_ids),
                Assignment.status == AssignmentState.published,
                Assignment.deleted_at.is_(None),
                or_(
                    AssignmentSubmission.id.is_(None),
                    (AssignmentSubmission.status == AssignmentStatus.pending)
                    & (AssignmentSubmission.is_completed == False),  # noqa: E712
                ),
            )
            .order_by(Assignment.due_date.asc())
            .limit(5)
        )
        asgns = (await self.db.execute(stmt_asgn)).scalars().all()
        pending_asgn_list = [
            {
                "id": a.id,
                "title": a.title,
                "due_date": a.due_date,
                "class_group_id": a.class_group_id,
            }
            for a in asgns
        ]

        # 11. Announcements
        stmt_ann = (
            select(Announcement)
            .outerjoin(AnnouncementTarget, AnnouncementTarget.announcement_id == Announcement.id)
            .where(
                Announcement.status == AnnouncementStatus.published,
                Announcement.deleted_at.is_(None),
                or_(
                    Announcement.target_scope == AnnouncementScope.all_students,
                    Announcement.class_group_id.in_(enrolled_class_ids),
                    AnnouncementTarget.class_group_id.in_(enrolled_class_ids),
                ),
            )
            .order_by(Announcement.published_at.desc())
            .limit(5)
        )
        recent_anns = (await self.db.execute(stmt_ann)).scalars().all()
        ann_list = [
            {"id": an.id, "title": an.title, "published_at": an.published_at, "is_pinned": an.is_pinned}
            for an in recent_anns
        ]

        return StudentDashboardResponse(
            date_context=today,
            has_class_membership=True,
            membership_status="enrolled",
            enrolled_classes_count=len(memberships),
            overall_attendance_percentage=overall_pct,
            total_conducted_classes=total_conducted,
            total_attended_classes=total_attended,
            subject_attendance=subject_summaries,
            below_80_warnings=warnings,
            attendance_streak=streak,
            next_7_days_agenda=agenda_items,
            monthly_calendar_summary=cal_summary,
            upcoming_exams=upcoming_exams_list,
            pending_assignments=pending_asgn_list,
            recent_announcements=ann_list,
            unread_notifications_count=unread_count,
            incomplete_daily_goals_count=incomp_goals,
            completed_daily_goals_count=comp_goals,
            pending_todos_count=pending_todos,
        )

    # ─────────────────────────────────────────────────────────
    # 3. Teacher Dashboard
    # ─────────────────────────────────────────────────────────

    async def get_teacher_dashboard(
        self, teacher: TeacherProfile, user: User
    ) -> TeacherDashboardResponse:
        """Consolidated dashboard for teacher role with class performance summaries."""
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")

        # 1. Accessible classes (owned or shared)
        stmt_classes = (
            select(ClassGroup)
            .outerjoin(ClassShare, ClassShare.class_group_id == ClassGroup.id)
            .where(
                or_(
                    ClassGroup.owner_id == teacher.id,
                    (ClassShare.shared_with_id == teacher.id)
                    & (ClassShare.status == ShareStatus.accepted),
                ),
                ClassGroup.deleted_at.is_(None),
            )
            .distinct()
        )
        classes = (await self.db.execute(stmt_classes)).scalars().all()
        class_ids = [c.id for c in classes]

        # 2. Pending leave requests count for teacher's classes
        pending_leaves_count = 0
        if class_ids:
            stmt_leaves = select(func.count(LeaveRequest.id)).where(
                LeaveRequest.class_group_id.in_(class_ids),
                LeaveRequest.status == LeaveStatus.pending,
                LeaveRequest.deleted_at.is_(None),
            )
            pending_leaves_count = (await self.db.execute(stmt_leaves)).scalar() or 0

        # 3. Assignments pending grading count
        pending_grading_count = 0
        if class_ids:
            stmt_grading = select(func.count(AssignmentSubmission.id)).join(
                Assignment, Assignment.id == AssignmentSubmission.assignment_id
            ).where(
                Assignment.class_group_id.in_(class_ids),
                AssignmentSubmission.status.in_([AssignmentStatus.submitted, AssignmentStatus.late_submitted]),
                AssignmentSubmission.marks_obtained.is_(None),
                AssignmentSubmission.deleted_at.is_(None),
            )
            pending_grading_count = (await self.db.execute(stmt_grading)).scalar() or 0

        # 4. Teacher's pending todos
        stmt_todos = select(func.count(TodoItem.id)).where(
            TodoItem.user_id == user.id,
            TodoItem.status == TodoStatus.pending,
            TodoItem.deleted_at.is_(None),
        )
        pending_todos = (await self.db.execute(stmt_todos)).scalar() or 0

        # 5. Next 7 days agenda
        prod_service = ProductivityService(self.db)
        agenda_data = await prod_service.get_dashboard_agenda(user)
        agenda_items = [item.model_dump() for item in agenda_data.items]

        # 6. Class performance summaries
        perf_summaries: List[ClassPerformanceSummaryItem] = []
        for cg in classes:
            summary_item = await self._compute_class_summary(cg)
            perf_summaries.append(summary_item)

        return TeacherDashboardResponse(
            date_context=today,
            total_classes_count=len(classes),
            pending_leave_requests_count=pending_leaves_count,
            assignments_pending_grading_count=pending_grading_count,
            pending_todos_count=pending_todos,
            next_7_days_agenda=agenda_items,
            classes_performance=perf_summaries,
        )

    async def _compute_class_summary(self, cg: ClassGroup) -> ClassPerformanceSummaryItem:
        """Helper to compute aggregate metrics and students below threshold for a class."""
        # 1. Enrolled students
        stmt_mems = (
            select(ClassMembership)
            .where(
                ClassMembership.class_group_id == cg.id,
                ClassMembership.is_active == True,  # noqa: E712
                ClassMembership.deleted_at.is_(None),
            )
            .options(joinedload(ClassMembership.student))
        )
        memberships = (await self.db.execute(stmt_mems)).scalars().all()
        student_count = len(memberships)

        # 2. Attendance records for this class
        stmt_recs = (
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(
                AttendanceSession.class_group_id == cg.id,
                AttendanceRecord.deleted_at.is_(None),
            )
            .options(joinedload(AttendanceRecord.session))
        )
        records = (await self.db.execute(stmt_recs)).scalars().all()

        total_recs = len(records)
        attended_recs = sum(
            1 for r in records if r.state in (AttendanceState.present, AttendanceState.late, "present", "late")
        )
        avg_pct = round((attended_recs / total_recs * 100), 2) if total_recs > 0 else 100.0

        # 3. Identify students below 80%
        below_students: List[StudentBelowThresholdItem] = []
        for mem in memberships:
            st_recs = [r for r in records if r.student_id == mem.student_id]
            st_cond = len(st_recs)
            st_att = sum(
                1
                for r in st_recs
                if r.state in (AttendanceState.present, AttendanceState.late, "present", "late")
            )
            st_pct = round((st_att / st_cond * 100), 2) if st_cond > 0 else 100.0
            if st_pct < 80.0 and st_cond > 0:
                shortage = max(0, int(math.ceil(4 * st_cond - 5 * st_att)))
                below_students.append(
                    StudentBelowThresholdItem(
                        student_id=mem.student_id,
                        public_id=mem.student.public_id,
                        full_name=mem.student.full_name,
                        roll_number=mem.roll_number,
                        percentage=st_pct,
                        conducted_classes=st_cond,
                        attended_classes=st_att,
                        shortage_classes=shortage,
                    )
                )

        # 4. Pending assignments in class
        stmt_asgn_cnt = select(func.count(Assignment.id)).where(
            Assignment.class_group_id == cg.id,
            Assignment.status == AssignmentState.published,
            Assignment.deleted_at.is_(None),
        )
        pending_asgns = (await self.db.execute(stmt_asgn_cnt)).scalar() or 0

        # 5. Recent trend (last 7 session dates)
        trend_map: Dict[str, Dict[str, int]] = {}
        for r in records:
            dt = r.session.session_date
            trend_map.setdefault(dt, {"cond": 0, "att": 0})
            trend_map[dt]["cond"] += 1
            if r.state in (AttendanceState.present, AttendanceState.late, "present", "late"):
                trend_map[dt]["att"] += 1

        recent_trends = [
            AttendanceTrendPoint(
                date=d,
                total_conducted=vals["cond"],
                total_attended=vals["att"],
                percentage=round((vals["att"] / vals["cond"] * 100), 2) if vals["cond"] > 0 else 100.0,
            )
            for d, vals in sorted(trend_map.items())[-7:]
        ]

        return ClassPerformanceSummaryItem(
            class_id=cg.id,
            class_name=cg.name,
            subject=cg.subject or "",
            total_students=student_count,
            average_attendance_percentage=avg_pct,
            students_below_threshold=below_students,
            pending_assignments_count=pending_asgns,
            recent_trend=recent_trends,
        )

    # ─────────────────────────────────────────────────────────
    # 4. Class Performance Detail Endpoint
    # ─────────────────────────────────────────────────────────

    async def get_class_performance_detail(
        self,
        teacher: TeacherProfile,
        class_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> ClassPerformanceDetailResponse:
        """Detailed performance analytics for a single class with date range filtering."""
        cg = await self._verify_teacher_class_access(teacher, class_id)

        # Enrolled students
        stmt_mems = (
            select(ClassMembership)
            .where(
                ClassMembership.class_group_id == cg.id,
                ClassMembership.is_active == True,  # noqa: E712
                ClassMembership.deleted_at.is_(None),
            )
            .options(joinedload(ClassMembership.student))
        )
        memberships = (await self.db.execute(stmt_mems)).scalars().all()

        # Attendance query with optional date filters
        stmt_sessions = select(AttendanceSession).where(
            AttendanceSession.class_group_id == cg.id,
            AttendanceSession.deleted_at.is_(None),
        )
        if start_date:
            stmt_sessions = stmt_sessions.where(AttendanceSession.session_date >= start_date)
        if end_date:
            stmt_sessions = stmt_sessions.where(AttendanceSession.session_date <= end_date)

        sessions = (await self.db.execute(stmt_sessions)).scalars().all()
        session_ids = [s.id for s in sessions]

        if not session_ids:
            return ClassPerformanceDetailResponse(
                class_id=cg.id,
                class_name=cg.name,
                subject=cg.subject or "",
                total_students=len(memberships),
                average_attendance_percentage=100.0,
                total_sessions_conducted=0,
                start_date=start_date,
                end_date=end_date,
                students_below_threshold=[],
                attendance_trend=[],
            )

        stmt_recs = (
            select(AttendanceRecord)
            .where(
                AttendanceRecord.session_id.in_(session_ids),
                AttendanceRecord.deleted_at.is_(None),
            )
            .options(joinedload(AttendanceRecord.session))
        )
        records = (await self.db.execute(stmt_recs)).scalars().all()

        total_recs = len(records)
        attended_recs = sum(
            1 for r in records if r.state in (AttendanceState.present, AttendanceState.late, "present", "late")
        )
        avg_pct = round((attended_recs / total_recs * 100), 2) if total_recs > 0 else 100.0

        # Below threshold students
        below_students: List[StudentBelowThresholdItem] = []
        for mem in memberships:
            st_recs = [r for r in records if r.student_id == mem.student_id]
            st_cond = len(st_recs)
            st_att = sum(
                1
                for r in st_recs
                if r.state in (AttendanceState.present, AttendanceState.late, "present", "late")
            )
            st_pct = round((st_att / st_cond * 100), 2) if st_cond > 0 else 100.0
            if st_pct < 80.0 and st_cond > 0:
                shortage = max(0, int(math.ceil(4 * st_cond - 5 * st_att)))
                below_students.append(
                    StudentBelowThresholdItem(
                        student_id=mem.student_id,
                        public_id=mem.student.public_id,
                        full_name=mem.student.full_name,
                        roll_number=mem.roll_number,
                        percentage=st_pct,
                        conducted_classes=st_cond,
                        attended_classes=st_att,
                        shortage_classes=shortage,
                    )
                )

        # Trend points
        trend_map: Dict[str, Dict[str, int]] = {}
        for r in records:
            dt = r.session.session_date
            trend_map.setdefault(dt, {"cond": 0, "att": 0})
            trend_map[dt]["cond"] += 1
            if r.state in (AttendanceState.present, AttendanceState.late, "present", "late"):
                trend_map[dt]["att"] += 1

        trends = [
            AttendanceTrendPoint(
                date=d,
                total_conducted=v["cond"],
                total_attended=v["att"],
                percentage=round((v["att"] / v["cond"] * 100), 2) if v["cond"] > 0 else 100.0,
            )
            for d, v in sorted(trend_map.items())
        ]

        return ClassPerformanceDetailResponse(
            class_id=cg.id,
            class_name=cg.name,
            subject=cg.subject or "",
            total_students=len(memberships),
            average_attendance_percentage=avg_pct,
            total_sessions_conducted=len(sessions),
            start_date=start_date,
            end_date=end_date,
            students_below_threshold=below_students,
            attendance_trend=trends,
        )

    # ─────────────────────────────────────────────────────────
    # 5. Individual Student Overview for Authorized Teachers
    # ─────────────────────────────────────────────────────────

    async def get_student_overview_for_teacher(
        self, teacher: TeacherProfile, student_id: str
    ) -> StudentOverviewResponse:
        """
        Retrieves complete academic, attendance, and assignment overview for a student.
        Strictly enforces that the teacher owns or co-teaches at least one class
        where the student is actively enrolled.
        """
        student = await self.db.get(StudentProfile, student_id)
        if not student:
            raise HTTPException(status_code=404, detail="Student profile not found.")

        # Verify teacher-student class relationship
        stmt_classes = (
            select(ClassGroup)
            .join(ClassMembership, ClassMembership.class_group_id == ClassGroup.id)
            .outerjoin(ClassShare, ClassShare.class_group_id == ClassGroup.id)
            .where(
                ClassMembership.student_id == student.id,
                ClassMembership.is_active == True,  # noqa: E712
                or_(
                    ClassGroup.owner_id == teacher.id,
                    (ClassShare.shared_with_id == teacher.id)
                    & (ClassShare.status == ShareStatus.accepted),
                ),
                ClassGroup.deleted_at.is_(None),
            )
        )
        accessible_classes = (await self.db.execute(stmt_classes)).scalars().all()
        if not accessible_classes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this student's records.",
            )

        # 1. Attendance records for student
        stmt_recs = (
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .join(ClassGroup, AttendanceSession.class_group_id == ClassGroup.id)
            .where(
                AttendanceRecord.student_id == student.id,
                AttendanceRecord.deleted_at.is_(None),
            )
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group)
            )
        )
        records = (await self.db.execute(stmt_recs)).scalars().all()

        total_cond = len(records)
        total_att = 0
        subject_map: Dict[str, Dict[str, int]] = {}
        date_records: Dict[str, List[AttendanceRecord]] = {}

        for r in records:
            subj = r.session.subject or r.session.class_group.subject or "General"
            subject_map.setdefault(subj, {"cond": 0, "att": 0, "abs": 0, "exc": 0})
            subject_map[subj]["cond"] += 1

            st = r.state.value if hasattr(r.state, "value") else str(r.state)
            if st in ("present", "late"):
                subject_map[subj]["att"] += 1
                total_att += 1
            elif st == "absent":
                subject_map[subj]["abs"] += 1
            elif st == "excused":
                subject_map[subj]["exc"] += 1

            date_records.setdefault(r.session.session_date, []).append(r)

        overall_pct = round((total_att / total_cond * 100), 2) if total_cond > 0 else 100.0

        subject_summaries: List[SubjectAttendanceSummary] = []
        warnings: List[Below80WarningSummary] = []

        for subj, counts in sorted(subject_map.items()):
            c = counts["cond"]
            a = counts["att"]
            pct = round((a / c * 100), 2) if c > 0 else 100.0
            is_below = pct < 80.0 and c > 0
            shortage = max(0, int(math.ceil(4 * c - 5 * a)))

            subject_summaries.append(
                SubjectAttendanceSummary(
                    subject=subj,
                    conducted_classes=c,
                    attended_classes=a,
                    absent_classes=counts["abs"],
                    excused_classes=counts["exc"],
                    percentage=pct,
                    is_below_80=is_below,
                    shortage_classes=shortage,
                )
            )
            if is_below:
                warnings.append(
                    Below80WarningSummary(
                        subject=subj,
                        percentage=pct,
                        conducted_classes=c,
                        attended_classes=a,
                        shortage_classes=shortage,
                        message=f"Attendance in {subj} is {pct}% (short by {shortage} classes).",
                    )
                )

        # Streak
        sorted_dates = sorted(date_records.keys(), reverse=True)
        streak = 0
        for sdate in sorted_dates:
            if any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) == "absent"
                for r in date_records[sdate]
            ):
                break
            streak += 1

        # 2. Exam marks history
        acad_service = AcademicService(self.db)
        teacher_user = await self.db.get(User, teacher.user_id)
        marks_history_resp = await acad_service.get_student_exam_history(student.id, teacher_user)
        marks_dict = marks_history_resp.model_dump()

        # 3. Assignments summary
        enrolled_class_ids = [c.id for c in accessible_classes]
        stmt_subs = (
            select(AssignmentSubmission)
            .join(Assignment, Assignment.id == AssignmentSubmission.assignment_id)
            .where(
                AssignmentSubmission.student_id == student.id,
                Assignment.class_group_id.in_(enrolled_class_ids),
                AssignmentSubmission.deleted_at.is_(None),
            )
        )
        subs = (await self.db.execute(stmt_subs)).scalars().all()
        submitted_cnt = sum(1 for s in subs if s.status in ("submitted", "late_submitted", "completed"))
        graded_cnt = sum(1 for s in subs if s.marks_obtained is not None)

        assignments_summary = {
            "total_assigned": len(subs),
            "submitted_count": submitted_cnt,
            "graded_count": graded_cnt,
        }

        enrolled_classes_info = [
            {"class_id": c.id, "class_name": c.name, "subject": c.subject}
            for c in accessible_classes
        ]

        return StudentOverviewResponse(
            student_id=student.id,
            public_id=student.public_id,
            full_name=student.full_name,
            enrolled_classes=enrolled_classes_info,
            overall_attendance_percentage=overall_pct,
            total_conducted_classes=total_cond,
            total_attended_classes=total_att,
            subject_attendance=subject_summaries,
            below_80_warnings=warnings,
            attendance_streak=streak,
            marks_history=marks_dict,
            assignments_summary=assignments_summary,
        )

    # ─────────────────────────────────────────────────────────
    # Helper: Teacher class access check
    # ─────────────────────────────────────────────────────────

    async def _verify_teacher_class_access(
        self, teacher: TeacherProfile, class_id: str
    ) -> ClassGroup:
        stmt = (
            select(ClassGroup)
            .outerjoin(ClassShare, ClassShare.class_group_id == ClassGroup.id)
            .where(
                ClassGroup.id == class_id,
                ClassGroup.deleted_at.is_(None),
                or_(
                    ClassGroup.owner_id == teacher.id,
                    (ClassShare.shared_with_id == teacher.id)
                    & (ClassShare.status == ShareStatus.accepted),
                ),
            )
        )
        cg = (await self.db.execute(stmt)).scalar_one_or_none()
        if not cg:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You do not have permission to access analytics for class {class_id}.",
            )
        return cg
