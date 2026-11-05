"""
app/services/attendance.py
──────────────────────────
Service layer for attendance sessions, atomic bulk marking,
audited corrections, subject-wise analytics, weighted aggregations,
80% threshold warnings, streak calculation, monthly calendar views,
end-of-day absence notices, and appeals.
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.attendance import (
    AbsenceNotice,
    AttendanceAppeal,
    AttendanceCorrectionAudit,
    AttendanceRecord,
    AttendanceSession,
)
from app.models.class_group import ClassGroup, ClassMembership, ClassShare
from app.models.communication import Notification
from app.models.enums import (
    AppealStatus,
    AttendanceState,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
)
from app.models.timetable import ScheduleException, TimetableSlot
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.attendance import (
    AbsenceNoticeResponse,
    AppealResponse,
    AttendanceCorrectionRequest,
    AttendanceRecordResponse,
    AttendanceSessionResponse,
    Below80WarningItem,
    BulkAttendanceMarkRequest,
    CalendarClassItem,
    CalendarDayItem,
    CorrectionAuditItem,
    MonthlyCalendarResponse,
    OverallAttendance,
    StudentAttendanceSummaryResponse,
    StudentRosterItem,
    SubjectAttendanceItem,
)

log = logging.getLogger("tempest.attendance")

def get_user_display_name(user: Optional[User]) -> str:
    if not user:
        return "System"
    # Access only already-loaded relationships to avoid triggering lazy loads
    # on detached / expired ORM objects across session boundaries.
    teacher_profile = user.__dict__.get("teacher_profile")
    if teacher_profile is not None:
        return teacher_profile.full_name
    student_profile = user.__dict__.get("student_profile")
    if student_profile is not None:
        return student_profile.full_name
    return user.email


# Color palette mappings for frontend display
STATUS_COLORS = {
    "present": {"code": "green", "hex": "#22C55E"},
    "absent": {"code": "red", "hex": "#EF4444"},
    "excused": {"code": "blue", "hex": "#3B82F6"},
    "upcoming": {"code": "gray", "hex": "#94A3B8"},
    "mixed": {"code": "yellow", "hex": "#F59E0B"},
    "empty": {"code": "slate", "hex": "#E2E8F0"},
}


class AttendanceService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Permission helpers ───────────────────────────────────────────────────

    async def _get_teacher_class_access(
        self, teacher_id: str, class_id: str
    ) -> Tuple[ClassGroup, bool, Optional[SharePermission]]:
        """
        Verify teacher ownership or active shared collaborator access.
        """
        stmt = (
            select(ClassGroup)
            .where(ClassGroup.id == class_id)
            .options(
                joinedload(ClassGroup.owner),
                selectinload(ClassGroup.shared_access),
            )
        )
        res = await self.db.execute(stmt)
        cg = res.scalar_one_or_none()
        if not cg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Class group not found.",
            )

        if cg.owner_id == teacher_id:
            return cg, True, SharePermission.full_access

        for share in cg.shared_access:
            if share.shared_with_id == teacher_id and share.status == ShareStatus.accepted:
                return cg, False, share.permission

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to take or manage attendance for this class group.",
        )

    def _ensure_can_mark_attendance(
        self, is_owner: bool, permission: Optional[SharePermission]
    ) -> None:
        if is_owner:
            return
        if permission in (SharePermission.mark_attendance, SharePermission.full_access):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your sharing permission does not permit marking or correcting attendance.",
        )

    # ── Roster Inspection ────────────────────────────────────────────────────

    async def get_class_roster(
        self, teacher: TeacherProfile, class_id: str, search: Optional[str] = None
    ) -> Tuple[ClassGroup, List[StudentRosterItem]]:
        """
        Return the active roster for an authorised teacher, with optional search by ID or name.
        """
        cg, _, _ = await self._get_teacher_class_access(teacher.id, class_id)

        stmt = (
            select(ClassMembership)
            .join(ClassMembership.student)
            .join(StudentProfile.user)
            .where(
                ClassMembership.class_group_id == class_id,
                ClassMembership.status == MembershipStatus.active,
            )
            .options(
                joinedload(ClassMembership.student).joinedload(StudentProfile.user)
            )
            .order_by(ClassMembership.roll_number.asc().nullslast(), StudentProfile.full_name.asc())
        )

        if search:
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    StudentProfile.full_name.ilike(q),
                    StudentProfile.public_id.ilike(q),
                    User.email.ilike(q),
                )
            )

        res = await self.db.execute(stmt)
        memberships = res.scalars().all()

        roster = [
            StudentRosterItem(
                student_id=m.student_id,
                public_id=m.student.public_id,
                full_name=m.student.full_name,
                roll_number=m.roll_number,
                email=m.student.user.email,
            )
            for m in memberships
        ]
        return cg, roster

    # ── Bulk Attendance Marking ──────────────────────────────────────────────

    async def bulk_mark_attendance(
        self, teacher: TeacherProfile, req: BulkAttendanceMarkRequest
    ) -> AttendanceSessionResponse:
        """
        Atomically mark attendance for a class occurrence.
        Supports default-present with absent overrides or explicit per-student states.
        Prevents duplicate sessions and duplicate records per student.
        Generates end-of-day absence notices for absent students.
        """
        cg, is_owner, perm = await self._get_teacher_class_access(teacher.id, req.class_group_id)
        self._ensure_can_mark_attendance(is_owner, perm)

        # 1. Check for existing session
        stmt_session = select(AttendanceSession).where(
            AttendanceSession.class_group_id == req.class_group_id,
            AttendanceSession.session_date == req.session_date,
            AttendanceSession.period_number == req.period_number,
        )
        res_session = await self.db.execute(stmt_session)
        existing_session = res_session.scalar_one_or_none()

        if existing_session:
            # Check if records already exist
            stmt_rec_count = select(func.count(AttendanceRecord.id)).where(
                AttendanceRecord.session_id == existing_session.id
            )
            rec_count = (await self.db.execute(stmt_rec_count)).scalar() or 0
            if rec_count > 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Attendance for class '{cg.name}' on {req.session_date} (Period {req.period_number}) "
                        "has already been marked. Use the audited correction endpoint to update records."
                    ),
                )
            session = existing_session
        else:
            session = AttendanceSession(
                class_group_id=req.class_group_id,
                session_date=req.session_date,
                period_number=req.period_number,
                subject=req.subject or cg.subject,
                timetable_slot_id=req.timetable_slot_id,
                opened_by_id=teacher.id,
                is_closed=True,
            )
            self.db.add(session)
            await self.db.flush()  # obtain session.id

        # 2. Fetch current eligible active roster
        stmt_roster = (
            select(ClassMembership)
            .join(ClassMembership.student)
            .join(StudentProfile.user)
            .where(
                ClassMembership.class_group_id == req.class_group_id,
                ClassMembership.status == MembershipStatus.active,
            )
            .options(
                joinedload(ClassMembership.student).joinedload(StudentProfile.user)
            )
        )
        active_members = (await self.db.execute(stmt_roster)).scalars().all()
        if not active_members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot mark attendance for a class group with no active students.",
            )

        active_student_ids = {m.student_id: m for m in active_members}

        # 3. Determine target state for each student
        target_states: Dict[str, AttendanceState] = {}
        if req.student_states:
            for item in req.student_states:
                if item.student_id in active_student_ids:
                    target_states[item.student_id] = item.state
        else:
            default_st = AttendanceState.present if req.default_present else AttendanceState.absent
            absent_set = set(req.absent_student_ids)
            for sid in active_student_ids:
                if sid in absent_set:
                    target_states[sid] = AttendanceState.absent
                else:
                    target_states[sid] = default_st

        # Expiry timestamp for absence notices: end of local day (23:59:59 UTC/local)
        notice_expiry = f"{req.session_date}T23:59:59Z"

        # 4. Atomic insertion of records, absence notices, and notifications
        records_to_add: List[AttendanceRecord] = []
        notices_to_add: List[AbsenceNotice] = []
        notifications_to_add: List[Notification] = []

        now_utc = datetime.now(timezone.utc).isoformat()
        subject_name = session.subject or cg.subject or "Class"

        for sid, member in active_student_ids.items():
            assigned_state = target_states.get(sid, AttendanceState.present)
            record = AttendanceRecord(
                session_id=session.id,
                student_id=sid,
                state=assigned_state,
                marked_by_id=teacher.id,
            )
            self.db.add(record)
            await self.db.flush()  # obtain record.id

            records_to_add.append(record)

            # If marked absent, create end-of-day absence notice and notification
            if assigned_state == AttendanceState.absent:
                notice = AbsenceNotice(
                    student_id=sid,
                    attendance_record_id=record.id,
                    notice_date=req.session_date,
                    subject=subject_name,
                    period_number=session.period_number,
                    expires_at=notice_expiry,
                    is_active=True,
                )
                notices_to_add.append(notice)

                notif = Notification(
                    recipient_id=member.student.user_id,
                    category=NotificationCategory.attendance,
                    title=f"Absence Notice: {subject_name} (Period {session.period_number})",
                    body=(
                        f"You were marked absent on {req.session_date} for Period {session.period_number} "
                        f"({subject_name}). You may appeal this record before the notice expires."
                    ),
                    action_reference=f"attendance_record:{record.id}",
                )
                notifications_to_add.append(notif)

        self.db.add_all(notices_to_add)
        self.db.add_all(notifications_to_add)

        await self.db.commit()

        # Build response schema
        res_items: List[AttendanceRecordResponse] = []
        present_count = 0
        absent_count = 0
        excused_count = 0

        for r in records_to_add:
            mem = active_student_ids[r.student_id]
            st_val = r.state.value if hasattr(r.state, "value") else str(r.state)
            if st_val in ("present", "late"):
                present_count += 1
            elif st_val == "absent":
                absent_count += 1
            elif st_val == "excused":
                excused_count += 1

            res_items.append(
                AttendanceRecordResponse(
                    id=r.id,
                    session_id=session.id,
                    student_id=r.student_id,
                    student_name=mem.student.full_name,
                    student_public_id=mem.student.public_id,
                    roll_number=mem.roll_number,
                    state=st_val,
                    marked_by_id=teacher.id,
                    marked_by_name=teacher.full_name,
                    resolved_by_appeal_id=r.resolved_by_appeal_id,
                    created_at=r.created_at.isoformat() if r.created_at else now_utc,
                    updated_at=r.updated_at.isoformat() if r.updated_at else now_utc,
                )
            )

        return AttendanceSessionResponse(
            id=session.id,
            class_group_id=cg.id,
            class_name=cg.name,
            session_date=session.session_date,
            period_number=session.period_number,
            subject=session.subject or cg.subject,
            timetable_slot_id=session.timetable_slot_id,
            opened_by_id=session.opened_by_id,
            is_closed=session.is_closed,
            total_records=len(records_to_add),
            present_count=present_count,
            absent_count=absent_count,
            excused_count=excused_count,
            records=res_items,
        )

    # ── Audited Correction ───────────────────────────────────────────────────

    async def correct_attendance_record(
        self, teacher: TeacherProfile, user: User, record_id: str, req: AttendanceCorrectionRequest
    ) -> Tuple[AttendanceRecord, AttendanceCorrectionAudit]:
        """
        Correct an attendance record with a mandatory reason and immutable audit entry.
        Does not overwrite prior state silently.
        Deactivates or generates absence notices as state shifts.
        """
        stmt = (
            select(AttendanceRecord)
            .where(AttendanceRecord.id == record_id)
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group),
                joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
            )
        )
        res = await self.db.execute(stmt)
        record = res.scalar_one_or_none()
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance record not found.",
            )

        cg, is_owner, perm = await self._get_teacher_class_access(
            teacher.id, record.session.class_group_id
        )
        self._ensure_can_mark_attendance(is_owner, perm)

        old_state_val = record.state.value if hasattr(record.state, "value") else str(record.state)
        new_state_val = req.new_state.value if hasattr(req.new_state, "value") else str(req.new_state)

        if old_state_val == new_state_val:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Record is already marked as '{new_state_val}'.",
            )

        # Update record
        record.state = req.new_state
        record.marked_by_id = teacher.id

        # Insert audit trail
        audit = AttendanceCorrectionAudit(
            attendance_record_id=record.id,
            actor_id=user.id,
            from_state=old_state_val,
            to_state=new_state_val,
            reason=req.reason.strip(),
        )
        self.db.add(audit)

        # Manage absence notices
        if old_state_val == "absent" and new_state_val in ("present", "late", "excused"):
            # Deactivate active notice
            stmt_notices = select(AbsenceNotice).where(
                AbsenceNotice.attendance_record_id == record.id,
                AbsenceNotice.is_active == True,  # noqa: E712
            )
            active_notices = (await self.db.execute(stmt_notices)).scalars().all()
            for an in active_notices:
                an.is_active = False

        elif new_state_val == "absent" and old_state_val != "absent":
            # Generate notice
            notice_expiry = f"{record.session.session_date}T23:59:59Z"
            subj = record.session.subject or record.session.class_group.subject or "Class"
            notice = AbsenceNotice(
                student_id=record.student_id,
                attendance_record_id=record.id,
                notice_date=record.session.session_date,
                subject=subj,
                period_number=record.session.period_number,
                expires_at=notice_expiry,
                is_active=True,
            )
            self.db.add(notice)

        await self.db.commit()
        await self.db.refresh(record)
        await self.db.refresh(audit)
        return record, audit

    async def get_record_audits(
        self, record_id: str, current_user: User, teacher_profile: Optional[TeacherProfile], student_profile: Optional[StudentProfile]
    ) -> List[CorrectionAuditItem]:
        """
        Fetch audit history for an attendance record, ensuring caller has appropriate access.
        """
        stmt = (
            select(AttendanceRecord)
            .where(AttendanceRecord.id == record_id)
            .options(
                joinedload(AttendanceRecord.session),
                selectinload(AttendanceRecord.audit_history)
                .selectinload(AttendanceCorrectionAudit.actor)
                .selectinload(User.teacher_profile),
                selectinload(AttendanceRecord.audit_history)
                .selectinload(AttendanceCorrectionAudit.actor)
                .selectinload(User.student_profile),
            )
        )
        res = await self.db.execute(stmt)
        record = res.scalar_one_or_none()
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance record not found.",
            )

        if student_profile and record.student_id != student_profile.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Students can only view audit logs for their own attendance records.",
            )

        if teacher_profile:
            await self._get_teacher_class_access(teacher_profile.id, record.session.class_group_id)

        audits = sorted(record.audit_history, key=lambda a: a.created_at, reverse=True)
        return [
            CorrectionAuditItem(
                id=a.id,
                attendance_record_id=a.attendance_record_id,
                from_state=a.from_state,
                to_state=a.to_state,
                actor_id=a.actor_id,
                actor_name=get_user_display_name(a.actor),
                reason=a.reason,
                created_at=a.created_at.isoformat() if a.created_at else "",
            )
            for a in audits
        ]

    # ── Attendance Aggregation, Analytics & Streak ───────────────────────────

    async def get_student_summary(
        self, student_profile_id: str
    ) -> StudentAttendanceSummaryResponse:
        """
        Calculate subject-wise and overall attendance percentage.
        Denominator definition:
          - Only eligible conducted attendance sessions (that actually took place).
          - Cancelled or future sessions are not in attendance_records, so they are naturally excluded.
          - Approved leave (excused) is preserved in raw counts and not silently credited as present.
        Overall percentage is a weighted aggregate across all conducted sessions:
          sum(attended_classes) / sum(conducted_classes) * 100.
        Persistent warnings generated for any subject below 80%.
        Streak calculated on consecutive class days with zero absences.
        """
        stmt_student = (
            select(StudentProfile)
            .where(StudentProfile.id == student_profile_id)
            .options(joinedload(StudentProfile.user))
        )
        res_st = await self.db.execute(stmt_student)
        student = res_st.scalar_one_or_none()
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student profile not found.",
            )

        # Fetch all attendance records with session and class_group info
        stmt_records = (
            select(AttendanceRecord)
            .where(AttendanceRecord.student_id == student_profile_id)
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group)
            )
        )
        records = (await self.db.execute(stmt_records)).scalars().all()

        # Group by subject
        subject_data: Dict[str, Dict[str, Any]] = {}
        # Also group by session date for streak calculation
        date_records: Dict[str, List[AttendanceRecord]] = {}

        for r in records:
            subj = r.session.subject or r.session.class_group.subject or "General"
            if subj not in subject_data:
                subject_data[subj] = {
                    "conducted": 0,
                    "attended": 0,
                    "absent": 0,
                    "excused": 0,
                }

            st_val = r.state.value if hasattr(r.state, "value") else str(r.state)
            subject_data[subj]["conducted"] += 1
            if st_val in ("present", "late"):
                subject_data[subj]["attended"] += 1
            elif st_val == "absent":
                subject_data[subj]["absent"] += 1
            elif st_val == "excused":
                subject_data[subj]["excused"] += 1

            s_date = r.session.session_date
            if s_date not in date_records:
                date_records[s_date] = []
            date_records[s_date].append(r)

        # Subject-wise calculations
        subject_items: List[SubjectAttendanceItem] = []
        below_80_warnings: List[Below80WarningItem] = []

        total_conducted = 0
        total_attended = 0
        total_absent = 0
        total_excused = 0

        for subj, counts in sorted(subject_data.items(), key=lambda x: x[0]):
            c = counts["conducted"]
            a = counts["attended"]
            ab = counts["absent"]
            ex = counts["excused"]

            total_conducted += c
            total_attended += a
            total_absent += ab
            total_excused += ex

            pct = round((a / c * 100), 2) if c > 0 else 100.0
            req_classes = math.ceil(0.80 * c)
            shortage_cls = max(0, req_classes - a)
            shortage_pct = (
                round((shortage_cls / req_classes * 100), 2)
                if req_classes > 0 and shortage_cls > 0
                else 0.0
            )

            is_below = pct < 80.0 and c > 0

            item = SubjectAttendanceItem(
                subject=subj,
                conducted_classes=c,
                attended_classes=a,
                absent_classes=ab,
                excused_classes=ex,
                percentage=pct,
                shortage_classes=shortage_cls,
                shortage_pct=shortage_pct,
                is_below_80=is_below,
            )
            subject_items.append(item)

            if is_below:
                warning = Below80WarningItem(
                    subject=subj,
                    percentage=pct,
                    conducted_classes=c,
                    attended_classes=a,
                    shortage_classes=shortage_cls,
                    message=(
                        f"Attendance in {subj} is {pct}% (below 80% minimum requirement). "
                        f"You need {shortage_cls} more attended class{'es' if shortage_cls != 1 else ''} "
                        "to restore compliant status."
                    ),
                )
                below_80_warnings.append(warning)

        # Weighted aggregate overall percentage
        overall_pct = (
            round((total_attended / total_conducted * 100), 2)
            if total_conducted > 0
            else 100.0
        )
        overall_req_cls = math.ceil(0.80 * total_conducted)
        overall_shortage_cls = max(0, overall_req_cls - total_attended)
        overall_shortage_pct = (
            round((overall_shortage_cls / overall_req_cls * 100), 2)
            if overall_req_cls > 0 and overall_shortage_cls > 0
            else 0.0
        )

        # Streak calculation:
        # Consecutive past class dates (descending) where student had zero unexcused absences.
        sorted_dates = sorted(date_records.keys(), reverse=True)
        streak_days = 0
        for d in sorted_dates:
            day_records = date_records[d]
            has_absence = any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) == "absent"
                for r in day_records
            )
            has_present = any(
                (r.state.value if hasattr(r.state, "value") else str(r.state)) in ("present", "late")
                for r in day_records
            )
            if not has_absence and has_present:
                streak_days += 1
            else:
                break

        overall = OverallAttendance(
            conducted_classes=total_conducted,
            attended_classes=total_attended,
            absent_classes=total_absent,
            excused_classes=total_excused,
            percentage=overall_pct,
            shortage_classes=overall_shortage_cls,
            shortage_pct=overall_shortage_pct,
            streak_days=streak_days,
            leave_policy="Approved leave (excused) is preserved in raw counts and not silently credited as present; conducted classes form the base denominator.",
        )

        return StudentAttendanceSummaryResponse(
            student_id=student.id,
            student_name=student.full_name,
            overall=overall,
            subjects=subject_items,
            below_80_warnings=below_80_warnings,
            has_warning=len(below_80_warnings) > 0,
        )

    # ── Monthly Calendar View ────────────────────────────────────────────────

    async def get_monthly_calendar(
        self, student_profile_id: str, year: int, month: int
    ) -> MonthlyCalendarResponse:
        """
        Return a monthly attendance calendar grouped by date with semantic status codes
        (present green, absent red, approved leave blue, upcoming gray).
        Also includes upcoming timetable sessions for active enrolled classes.
        """
        month_prefix = f"{year:04d}-{month:02d}"

        # 1. Fetch attendance records in this month
        stmt_records = (
            select(AttendanceRecord)
            .join(AttendanceRecord.session)
            .where(
                AttendanceRecord.student_id == student_profile_id,
                AttendanceSession.session_date.like(f"{month_prefix}-%"),
            )
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group),
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.opened_by).joinedload(TeacherProfile.user),
            )
            .order_by(AttendanceSession.session_date.asc(), AttendanceSession.period_number.asc())
        )
        records = (await self.db.execute(stmt_records)).scalars().all()

        days_map: Dict[str, List[CalendarClassItem]] = {}
        for r in records:
            d_str = r.session.session_date
            if d_str not in days_map:
                days_map[d_str] = []

            st_val = r.state.value if hasattr(r.state, "value") else str(r.state)
            if st_val in ("present", "late"):
                status_code = "present"
            elif st_val == "excused":
                status_code = "excused"
            else:
                status_code = "absent"

            color_info = STATUS_COLORS[status_code]
            teacher_name = None
            if r.session.opened_by:
                teacher_name = r.session.opened_by.full_name

            days_map[d_str].append(
                CalendarClassItem(
                    session_id=r.session.id,
                    record_id=r.id,
                    period_number=r.session.period_number,
                    subject=r.session.subject or r.session.class_group.subject,
                    teacher_name=teacher_name,
                    status=status_code,
                    color_code=color_info["code"],
                    color_hex=color_info["hex"],
                )
            )

        # 2. Add upcoming timetable slots for remaining days of the month
        # Active enrolled classes
        stmt_classes = (
            select(ClassMembership.class_group_id)
            .where(
                ClassMembership.student_id == student_profile_id,
                ClassMembership.status == MembershipStatus.active,
            )
        )
        class_ids = (await self.db.execute(stmt_classes)).scalars().all()

        if class_ids:
            # Slots for these classes
            stmt_slots = (
                select(TimetableSlot)
                .where(TimetableSlot.class_group_id.in_(class_ids))
                .options(
                    joinedload(TimetableSlot.class_group).joinedload(ClassGroup.owner).joinedload(TeacherProfile.user)
                )
            )
            slots = (await self.db.execute(stmt_slots)).scalars().all()

            # Schedule exceptions
            stmt_ex = select(ScheduleException).where(
                ScheduleException.class_group_id.in_(class_ids),
                ScheduleException.exception_date.like(f"{month_prefix}-%"),
            )
            exceptions = (await self.db.execute(stmt_ex)).scalars().all()
            cancelled_keys = {
                (ex.exception_date, ex.slot_id)
                for ex in exceptions
                if ex.is_cancelled and ex.slot_id
            }

            from calendar import monthrange
            _, num_days = monthrange(year, month)
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

            day_name_map = {0: "mon", 1: "tue", 2: "wed", 3: "thu", 4: "fri", 5: "sat", 6: "sun"}

            for day_int in range(1, num_days + 1):
                date_str = f"{year:04d}-{month:02d}-{day_int:02d}"
                # Only include upcoming for today or future dates
                if date_str < today_str:
                    continue

                dt_obj = datetime.strptime(date_str, "%Y-%m-%d")
                weekday_code = day_name_map[dt_obj.weekday()]

                # Matching slots
                day_slots = [
                    s for s in slots
                    if (s.day_of_week.value if hasattr(s.day_of_week, "value") else str(s.day_of_week)) == weekday_code
                ]
                for s in day_slots:
                    if (date_str, s.id) in cancelled_keys:
                        continue
                    # Check if attendance was already marked for this date and period
                    existing_items = days_map.get(date_str, [])
                    if any(item.period_number == s.period_number for item in existing_items):
                        continue

                    if date_str not in days_map:
                        days_map[date_str] = []

                    t_name = None
                    if s.class_group and s.class_group.owner:
                        t_name = s.class_group.owner.full_name

                    color_info = STATUS_COLORS["upcoming"]
                    days_map[date_str].append(
                        CalendarClassItem(
                            session_id=None,
                            record_id=None,
                            period_number=s.period_number,
                            subject=s.subject or s.class_group.subject,
                            teacher_name=t_name,
                            status="upcoming",
                            color_code=color_info["code"],
                            color_hex=color_info["hex"],
                        )
                    )

        # 3. Assemble Day Items
        result_days: Dict[str, CalendarDayItem] = {}
        for d_str, items in sorted(days_map.items()):
            items.sort(key=lambda x: x.period_number)
            statuses = {it.status for it in items}

            if not statuses:
                day_status = "empty"
            elif len(statuses) == 1:
                day_status = list(statuses)[0]
            elif "absent" in statuses:
                day_status = "absent"  # Absent takes precedence for attention
            elif "excused" in statuses and "present" in statuses:
                day_status = "mixed"
            elif "present" in statuses and "upcoming" in statuses:
                day_status = "present"
            else:
                day_status = "mixed"

            c_info = STATUS_COLORS.get(day_status, STATUS_COLORS["empty"])
            result_days[d_str] = CalendarDayItem(
                date=d_str,
                overall_status=day_status,
                color_code=c_info["code"],
                color_hex=c_info["hex"],
                classes=items,
            )

        return MonthlyCalendarResponse(
            student_id=student_profile_id,
            year=year,
            month=month,
            days=result_days,
        )

    # ── Absence Notices ──────────────────────────────────────────────────────

    async def get_student_notices(
        self, student_profile_id: str, include_expired: bool = False
    ) -> List[AbsenceNoticeResponse]:
        """
        List absence notices for a student, active until end of local day.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        stmt = (
            select(AbsenceNotice)
            .where(AbsenceNotice.student_id == student_profile_id)
            .order_by(AbsenceNotice.created_at.desc())
        )
        if not include_expired:
            stmt = stmt.where(
                AbsenceNotice.is_active == True,  # noqa: E712
                AbsenceNotice.expires_at >= now_iso,
            )

        notices = (await self.db.execute(stmt)).scalars().all()
        return [
            AbsenceNoticeResponse(
                id=n.id,
                student_id=n.student_id,
                attendance_record_id=n.attendance_record_id,
                notice_date=n.notice_date,
                subject=n.subject,
                period_number=n.period_number,
                expires_at=n.expires_at,
                is_active=n.is_active,
            )
            for n in notices
        ]

    # ── Attendance Appeals Workflow ──────────────────────────────────────────

    async def create_appeal(
        self, student: StudentProfile, record_id: str, reason: str, note: Optional[str] = None
    ) -> AppealResponse:
        """
        Submit an appeal against an absence record.
        Ensures record belongs to student, is marked absent, and prevents duplicate active appeals.
        Notifies class teacher.
        """
        stmt_rec = (
            select(AttendanceRecord)
            .where(AttendanceRecord.id == record_id)
            .options(
                joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group),
                selectinload(AttendanceRecord.appeals),
            )
        )
        res = await self.db.execute(stmt_rec)
        record = res.scalar_one_or_none()
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance record not found.",
            )

        if record.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only appeal attendance records marked for yourself.",
            )

        st_val = record.state.value if hasattr(record.state, "value") else str(record.state)
        if st_val != "absent":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only records marked as absent can be appealed.",
            )

        # Check existing active appeals
        for existing in record.appeals:
            status_val = existing.status.value if hasattr(existing.status, "value") else str(existing.status)
            if status_val == "pending":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An appeal is already pending review for this attendance record.",
                )

        full_reason = reason.strip()
        if note:
            full_reason += f" | Supporting note: {note.strip()}"

        appeal = AttendanceAppeal(
            attendance_record_id=record.id,
            student_id=student.id,
            reason=full_reason,
            status=AppealStatus.pending,
        )
        self.db.add(appeal)
        await self.db.flush()

        # Notify responsible teacher
        cg = record.session.class_group
        stmt_owner = (
            select(TeacherProfile)
            .where(TeacherProfile.id == cg.owner_id)
            .options(joinedload(TeacherProfile.user))
        )
        owner_res = await self.db.execute(stmt_owner)
        owner = owner_res.scalar_one_or_none()
        if owner and owner.user_id:
            notif = Notification(
                recipient_id=owner.user_id,
                category=NotificationCategory.attendance,
                title=f"New Attendance Appeal: {student.full_name}",
                body=(
                    f"Student {student.full_name} ({student.public_id}) submitted an appeal for "
                    f"{record.session.subject or cg.subject} on {record.session.session_date} (Period {record.session.period_number})."
                ),
                action_reference=f"attendance_appeal:{appeal.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(appeal)

        return AppealResponse(
            id=appeal.id,
            attendance_record_id=appeal.attendance_record_id,
            student_id=appeal.student_id,
            student_name=student.full_name,
            session_date=record.session.session_date,
            period_number=record.session.period_number,
            subject=record.session.subject or cg.subject,
            reason=appeal.reason,
            status=appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status),
            reviewer_id=None,
            reviewer_name=None,
            reviewer_note=None,
            decided_at=None,
            created_at=appeal.created_at.isoformat() if appeal.created_at else "",
        )

    async def decide_appeal(
        self,
        teacher: TeacherProfile,
        user: User,
        appeal_id: str,
        decision: str,  # "upheld" or "dismissed"
        reviewer_note: Optional[str] = None,
    ) -> AppealResponse:
        """
        Review an appeal.
        On approval (upheld): corrects attendance record to present via audited correction.
        On rejection (dismissed): preserves original attendance and logs teacher note.
        Notifies student.
        """
        stmt = (
            select(AttendanceAppeal)
            .where(AttendanceAppeal.id == appeal_id)
            .options(
                joinedload(AttendanceAppeal.attendance_record).joinedload(AttendanceRecord.session).joinedload(AttendanceSession.class_group),
                joinedload(AttendanceAppeal.student).joinedload(StudentProfile.user),
            )
        )
        res = await self.db.execute(stmt)
        appeal = res.scalar_one_or_none()
        if not appeal:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance appeal not found.",
            )

        cg, is_owner, perm = await self._get_teacher_class_access(
            teacher.id, appeal.attendance_record.session.class_group_id
        )
        self._ensure_can_mark_attendance(is_owner, perm)

        status_val = appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status)
        if status_val != "pending":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Appeal has already been decided with status '{status_val}'.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        appeal.reviewer_id = teacher.id
        appeal.reviewer_note = reviewer_note
        appeal.decided_at = now_iso

        subj = (
            appeal.attendance_record.session.subject
            or appeal.attendance_record.session.class_group.subject
            or "Class"
        )
        rec = appeal.attendance_record

        if decision == "upheld":
            appeal.status = AppealStatus.upheld
            old_state_val = rec.state.value if hasattr(rec.state, "value") else str(rec.state)
            rec.state = AttendanceState.present
            rec.resolved_by_appeal_id = appeal.id

            # Create audited correction
            audit = AttendanceCorrectionAudit(
                attendance_record_id=rec.id,
                actor_id=user.id,
                from_state=old_state_val,
                to_state="present",
                reason=f"Appeal upheld: {reviewer_note or appeal.reason}",
            )
            self.db.add(audit)

            # Invalidate absence notice
            stmt_notices = select(AbsenceNotice).where(
                AbsenceNotice.attendance_record_id == rec.id,
                AbsenceNotice.is_active == True,  # noqa: E712
            )
            notices = (await self.db.execute(stmt_notices)).scalars().all()
            for an in notices:
                an.is_active = False

            # Student notification
            notif = Notification(
                recipient_id=appeal.student.user_id,
                category=NotificationCategory.attendance,
                title="Attendance Appeal Upheld",
                body=(
                    f"Your attendance appeal for {subj} on {rec.session.session_date} (Period {rec.session.period_number}) "
                    "was upheld. Your attendance record has been corrected to present."
                ),
                action_reference=f"attendance_record:{rec.id}",
            )
            self.db.add(notif)

        else:
            appeal.status = AppealStatus.dismissed
            # Student notification
            notif = Notification(
                recipient_id=appeal.student.user_id,
                category=NotificationCategory.attendance,
                title="Attendance Appeal Dismissed",
                body=(
                    f"Your attendance appeal for {subj} on {rec.session.session_date} (Period {rec.session.period_number}) "
                    f"was dismissed. Teacher note: {reviewer_note or 'No note provided.'}"
                ),
                action_reference=f"attendance_record:{rec.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(appeal)

        return AppealResponse(
            id=appeal.id,
            attendance_record_id=rec.id,
            student_id=appeal.student_id,
            student_name=appeal.student.full_name,
            session_date=rec.session.session_date,
            period_number=rec.session.period_number,
            subject=subj,
            reason=appeal.reason,
            status=appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status),
            reviewer_id=teacher.id,
            reviewer_name=teacher.full_name,
            reviewer_note=appeal.reviewer_note,
            decided_at=appeal.decided_at,
            created_at=appeal.created_at.isoformat() if appeal.created_at else "",
        )
