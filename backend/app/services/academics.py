"""
app/services/academics.py
─────────────────────────
Service layer for examinations, conflict detection, marks grading,
audit trails, performance trend calculations, and assignments.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.academics import (
    Assignment,
    AssignmentSubmission,
    Exam,
    ExamMark,
    ExamMarkAuditEntry,
)
from app.models.class_group import ClassGroup, ClassMembership, ClassShare
from app.models.communication import Notification
from app.models.enums import (
    AssignmentState,
    AssignmentStatus,
    ExamStatus,
    ExamType,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
)
from app.models.timetable import TimetableSlot
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.academics import (
    AssignmentCountsResponse,
    AssignmentCreateRequest,
    AssignmentGradeRequest,
    AssignmentPersonalCompleteRequest,
    AssignmentResponse,
    AssignmentSubmissionRequest,
    AssignmentSubmissionResponse,
    AssignmentUpdateRequest,
    BulkExamMarksRequest,
    ExamConflictCheckResponse,
    ExamConflictItem,
    ExamCreateRequest,
    ExamMarkAuditResponse,
    ExamMarkCorrectionRequest,
    ExamMarkResponse,
    ExamResponse,
    ExamUpdateRequest,
    StudentExamHistoryResponse,
    SubjectPerformanceSummary,
    SubjectTrendPoint,
)
from app.services.attendance import get_user_display_name

log = logging.getLogger("tempest.academics")


class AcademicService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Permission helpers ───────────────────────────────────────────────────

    async def _get_teacher_class_access(
        self, teacher_id: str, class_id: str
    ) -> ClassGroup:
        """Verify teacher owns or has active management share on the class group."""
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
            return cg

        for share in cg.shared_access:
            if (
                share.shared_with_id == teacher_id
                and share.status == ShareStatus.accepted
                and share.permission in (
                    SharePermission.manage_roster,
                    SharePermission.manage_schedule,
                    SharePermission.full_access,
                )
            ):
                return cg

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have management access for this class.",
        )

    async def _verify_student_enrolled(
        self, student_id: str, class_id: str
    ) -> ClassMembership:
        """Verify student is an active member of the class group."""
        stmt = select(ClassMembership).where(
            ClassMembership.class_group_id == class_id,
            ClassMembership.student_id == student_id,
            ClassMembership.status == MembershipStatus.active,
        )
        mem = (await self.db.execute(stmt)).scalar_one_or_none()
        if not mem:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not an active member of this class.",
            )
        return mem

    # ── Exam Conflict Detection ──────────────────────────────────────────────

    async def check_exam_conflicts(
        self,
        class_group_id: str,
        exam_date: str,
        start_time: str,
        end_time: str,
        exclude_exam_id: Optional[str] = None,
    ) -> List[ExamConflictItem]:
        """
        Detect exam conflicts with:
        1. Other scheduled/published exams on the same date/time for enrolled students.
        2. Regular timetable class slots scheduled for enrolled students on that day of week.
        """
        # 1. Fetch all active students in target class group
        stmt_students = (
            select(StudentProfile)
            .join(ClassMembership, ClassMembership.student_id == StudentProfile.id)
            .where(
                ClassMembership.class_group_id == class_group_id,
                ClassMembership.status == MembershipStatus.active,
            )
        )
        students = (await self.db.execute(stmt_students)).scalars().all()
        if not students:
            return []

        student_ids = [s.id for s in students]
        student_map = {s.id: s for s in students}

        conflicts: List[ExamConflictItem] = []

        # 2. Check overlapping exams across any class where these students are enrolled
        # Overlap: (other.start_time < proposed.end_time) AND (other.end_time > proposed.start_time)
        stmt_exams = (
            select(Exam, ClassMembership.student_id)
            .join(ClassGroup, ClassGroup.id == Exam.class_group_id)
            .join(ClassMembership, ClassMembership.class_group_id == ClassGroup.id)
            .where(
                ClassMembership.student_id.in_(student_ids),
                ClassMembership.status == MembershipStatus.active,
                Exam.exam_date == exam_date,
                Exam.status.in_([ExamStatus.published.value, ExamStatus.draft.value]),
                Exam.start_time < end_time,
                Exam.end_time > start_time,
            )
        )
        if exclude_exam_id:
            stmt_exams = stmt_exams.where(Exam.id != exclude_exam_id)

        res_exams = await self.db.execute(stmt_exams)
        for exam_obj, sid in res_exams.all():
            st = student_map.get(sid)
            if not st:
                continue
            conflicts.append(
                ExamConflictItem(
                    conflict_type="exam_overlap",
                    student_id=st.id,
                    student_name=st.full_name,
                    student_public_id=st.public_id,
                    conflicting_title=exam_obj.name,
                    conflicting_subject=exam_obj.subject,
                    date=exam_date,
                    start_time=exam_obj.start_time or "",
                    end_time=exam_obj.end_time or "",
                    message=(
                        f"Student {st.full_name} has another examination '{exam_obj.name}' "
                        f"scheduled on {exam_date} from {exam_obj.start_time} to {exam_obj.end_time}."
                    ),
                )
            )

        # 3. Check regular timetable slots on this day of week
        try:
            day_name = datetime.strptime(exam_date, "%Y-%m-%d").strftime("%A").lower()
        except ValueError:
            return conflicts

        stmt_slots = (
            select(TimetableSlot, ClassMembership.student_id, ClassGroup.name)
            .join(ClassGroup, ClassGroup.id == TimetableSlot.class_group_id)
            .join(ClassMembership, ClassMembership.class_group_id == ClassGroup.id)
            .where(
                ClassMembership.student_id.in_(student_ids),
                ClassMembership.status == MembershipStatus.active,
                TimetableSlot.day_of_week == day_name,
                TimetableSlot.deleted_at.is_(None),
                TimetableSlot.start_time < end_time,
                TimetableSlot.end_time > start_time,
            )
        )
        res_slots = await self.db.execute(stmt_slots)
        for slot_obj, sid, cg_name in res_slots.all():
            st = student_map.get(sid)
            if not st:
                continue
            conflicts.append(
                ExamConflictItem(
                    conflict_type="class_overlap",
                    student_id=st.id,
                    student_name=st.full_name,
                    student_public_id=st.public_id,
                    conflicting_title=f"Class Session: {cg_name}",
                    conflicting_subject=slot_obj.subject,
                    date=exam_date,
                    start_time=slot_obj.start_time,
                    end_time=slot_obj.end_time,
                    message=(
                        f"Student {st.full_name} has a scheduled class '{cg_name}' ({slot_obj.subject or 'General'}) "
                        f"on {exam_date} ({day_name.title()}) from {slot_obj.start_time} to {slot_obj.end_time}."
                    ),
                )
            )

        return conflicts

    # ── Exam CRUD & Publishing ───────────────────────────────────────────────

    async def create_exam(
        self, teacher: TeacherProfile, user: User, req: ExamCreateRequest
    ) -> ExamResponse:
        cg = await self._get_teacher_class_access(teacher.id, req.class_group_id)

        # Conflict detection
        conflicts = await self.check_exam_conflicts(
            class_group_id=req.class_group_id,
            exam_date=req.exam_date,
            start_time=req.start_time,
            end_time=req.end_time,
        )
        if conflicts and not req.ignore_conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error": "EXAM_SCHEDULE_CONFLICT",
                    "message": f"Detected {len(conflicts)} conflict(s) with existing exams or class schedules for enrolled students.",
                    "conflicts": [c.model_dump() for c in conflicts],
                },
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        exam_status = ExamStatus.published.value if req.publish else ExamStatus.draft.value
        published_at = now_iso if req.publish else None

        exam = Exam(
            class_group_id=req.class_group_id,
            created_by_id=teacher.id,
            name=req.name.strip(),
            exam_type=req.exam_type or "other",
            subject=req.subject or cg.subject,
            academic_term=req.academic_term,
            max_marks=req.max_marks,
            exam_date=req.exam_date,
            start_time=req.start_time,
            end_time=req.end_time,
            venue=req.venue,
            description=req.description,
            status=exam_status,
            published_at=published_at,
        )
        self.db.add(exam)
        await self.db.flush()

        # If published, dispatch notifications to all enrolled students
        if req.publish:
            await self._notify_exam_published(exam, cg)

        await self.db.commit()
        await self.db.refresh(exam)
        return await self._format_exam_response(exam)

    async def update_exam(
        self, teacher: TeacherProfile, user: User, exam_id: str, req: ExamUpdateRequest
    ) -> ExamResponse:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        cg = await self._get_teacher_class_access(teacher.id, exam.class_group_id)

        date_changed = (
            (req.exam_date and req.exam_date != exam.exam_date)
            or (req.start_time and req.start_time != exam.start_time)
            or (req.end_time and req.end_time != exam.end_time)
        )
        if date_changed:
            target_date = req.exam_date or exam.exam_date or ""
            target_start = req.start_time or exam.start_time or ""
            target_end = req.end_time or exam.end_time or ""
            if target_end <= target_start:
                raise HTTPException(status_code=422, detail="end_time must be later than start_time.")

            conflicts = await self.check_exam_conflicts(
                class_group_id=exam.class_group_id,
                exam_date=target_date,
                start_time=target_start,
                end_time=target_end,
                exclude_exam_id=exam.id,
            )
            if conflicts and not req.ignore_conflicts:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "error": "EXAM_SCHEDULE_CONFLICT",
                        "message": f"Detected {len(conflicts)} conflict(s) with updated schedule.",
                        "conflicts": [c.model_dump() for c in conflicts],
                    },
                )

        if req.name is not None:
            exam.name = req.name.strip()
        if req.subject is not None:
            exam.subject = req.subject
        if req.academic_term is not None:
            exam.academic_term = req.academic_term
        if req.exam_type is not None:
            exam.exam_type = req.exam_type
        if req.max_marks is not None:
            exam.max_marks = req.max_marks
        if req.exam_date is not None:
            exam.exam_date = req.exam_date
        if req.start_time is not None:
            exam.start_time = req.start_time
        if req.end_time is not None:
            exam.end_time = req.end_time
        if req.venue is not None:
            exam.venue = req.venue
        if req.description is not None:
            exam.description = req.description

        await self.db.commit()
        await self.db.refresh(exam)
        return await self._format_exam_response(exam)

    async def publish_exam(
        self, teacher: TeacherProfile, user: User, exam_id: str
    ) -> ExamResponse:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        cg = await self._get_teacher_class_access(teacher.id, exam.class_group_id)
        exam.status = ExamStatus.published.value
        exam.published_at = datetime.now(timezone.utc).isoformat()

        await self._notify_exam_published(exam, cg)
        await self.db.commit()
        await self.db.refresh(exam)
        return await self._format_exam_response(exam)

    async def cancel_exam(
        self, teacher: TeacherProfile, user: User, exam_id: str
    ) -> ExamResponse:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        cg = await self._get_teacher_class_access(teacher.id, exam.class_group_id)
        exam.status = ExamStatus.cancelled.value

        # Notify students of cancellation
        stmt_students = select(StudentProfile).join(
            ClassMembership, ClassMembership.student_id == StudentProfile.id
        ).where(
            ClassMembership.class_group_id == cg.id,
            ClassMembership.status == MembershipStatus.active,
        )
        students = (await self.db.execute(stmt_students)).scalars().all()
        for s in students:
            if s.user_id:
                self.db.add(
                    Notification(
                        recipient_id=s.user_id,
                        category=NotificationCategory.exam,
                        title=f"Exam Cancelled: {exam.name}",
                        body=f"The exam '{exam.name}' for {cg.name} ({exam.subject}) on {exam.exam_date} has been cancelled.",
                        action_reference=f"exam:{exam.id}",
                    )
                )

        await self.db.commit()
        await self.db.refresh(exam)
        return await self._format_exam_response(exam)

    async def list_exams(
        self,
        user: User,
        class_group_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        subject: Optional[str] = None,
        academic_term: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ExamResponse]:
        stmt = (
            select(Exam)
            .options(
                joinedload(Exam.class_group),
                joinedload(Exam.created_by),
                selectinload(Exam.marks),
            )
            .order_by(Exam.exam_date.desc(), Exam.start_time.asc())
        )

        if user.role == "teacher":
            # Teacher sees exams for owned or shared classes
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == user.teacher_profile.id)
            owned_ids = set((await self.db.execute(stmt_owned)).scalars().all())
            stmt_shared = select(ClassShare.class_group_id).where(
                ClassShare.shared_with_id == user.teacher_profile.id,
                ClassShare.status == ShareStatus.accepted,
            )
            shared_ids = set((await self.db.execute(stmt_shared)).scalars().all())
            accessible = list(owned_ids.union(shared_ids))
            if not accessible:
                return []
            stmt = stmt.where(Exam.class_group_id.in_(accessible))
            if status_filter:
                stmt = stmt.where(Exam.status == status_filter)
        else:
            # Student sees only published or cancelled exams for enrolled classes
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == user.student_profile.id,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()
            if not enrolled_ids:
                return []
            stmt = stmt.where(
                Exam.class_group_id.in_(enrolled_ids),
                Exam.status.in_([ExamStatus.published.value, ExamStatus.cancelled.value]),
            )

        if class_group_id:
            stmt = stmt.where(Exam.class_group_id == class_group_id)
        if subject:
            stmt = stmt.where(Exam.subject == subject)
        if academic_term:
            stmt = stmt.where(Exam.academic_term == academic_term)
        if from_date:
            stmt = stmt.where(Exam.exam_date >= from_date)
        if to_date:
            stmt = stmt.where(Exam.exam_date <= to_date)

        stmt = stmt.limit(limit).offset(offset)
        exams = (await self.db.execute(stmt)).scalars().all()
        return [await self._format_exam_response(e) for e in exams]

    async def get_upcoming_exams(self, user: User) -> List[ExamResponse]:
        """Expose upcoming published examinations for student dashboard and reminders."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if user.role == "student":
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == user.student_profile.id,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()
            if not enrolled_ids:
                return []

            stmt = (
                select(Exam)
                .where(
                    Exam.class_group_id.in_(enrolled_ids),
                    Exam.status == ExamStatus.published.value,
                    Exam.exam_date >= today,
                )
                .options(joinedload(Exam.class_group), joinedload(Exam.created_by))
                .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
            )
            exams = (await self.db.execute(stmt)).scalars().all()
            return [await self._format_exam_response(e) for e in exams]
        else:
            # Teacher upcoming
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == user.teacher_profile.id)
            accessible = (await self.db.execute(stmt_owned)).scalars().all()
            if not accessible:
                return []
            stmt = (
                select(Exam)
                .where(
                    Exam.class_group_id.in_(accessible),
                    Exam.exam_date >= today,
                )
                .options(joinedload(Exam.class_group), joinedload(Exam.created_by))
                .order_by(Exam.exam_date.asc(), Exam.start_time.asc())
            )
            exams = (await self.db.execute(stmt)).scalars().all()
            return [await self._format_exam_response(e) for e in exams]

    async def get_exam_detail(self, exam_id: str, user: User) -> ExamResponse:
        stmt = (
            select(Exam)
            .where(Exam.id == exam_id)
            .options(
                joinedload(Exam.class_group),
                joinedload(Exam.created_by),
                selectinload(Exam.marks),
            )
        )
        exam = (await self.db.execute(stmt)).scalar_one_or_none()
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        if user.role == "student":
            await self._verify_student_enrolled(user.student_profile.id, exam.class_group_id)
            if exam.status == ExamStatus.draft.value:
                raise HTTPException(status_code=403, detail="Exam details are not yet published.")
        else:
            await self._get_teacher_class_access(user.teacher_profile.id, exam.class_group_id)

        return await self._format_exam_response(exam)

    # ── Marks Management & Grading ───────────────────────────────────────────

    async def enter_marks(
        self, teacher: TeacherProfile, user: User, exam_id: str, req: BulkExamMarksRequest
    ) -> List[ExamMarkResponse]:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        cg = await self._get_teacher_class_access(teacher.id, exam.class_group_id)

        now_iso = datetime.now(timezone.utc).isoformat()
        results: List[ExamMark] = []

        for entry in req.marks:
            # Validate numeric bounds
            if entry.marks_obtained < Decimal("0"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Marks obtained cannot be negative: {entry.marks_obtained}",
                )
            if entry.marks_obtained > exam.max_marks:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Marks obtained ({entry.marks_obtained}) cannot exceed maximum marks ({exam.max_marks}).",
                )

            # Enforce active membership
            await self._verify_student_enrolled(entry.student_id, exam.class_group_id)

            # Check existing mark
            stmt_mark = select(ExamMark).where(
                ExamMark.exam_id == exam.id,
                ExamMark.student_id == entry.student_id,
            )
            existing = (await self.db.execute(stmt_mark)).scalar_one_or_none()

            if existing:
                prev = existing.marks_obtained
                existing.marks_obtained = entry.marks_obtained
                existing.notes = entry.notes
                existing.entered_by_id = teacher.id
                if req.publish_now:
                    existing.is_published = True
                    existing.published_at = now_iso

                audit = ExamMarkAuditEntry(
                    exam_mark_id=existing.id,
                    actor_id=user.id,
                    previous_marks=prev,
                    new_marks=entry.marks_obtained,
                    reason=entry.notes or "Marks updated by teacher.",
                )
                self.db.add(audit)
                results.append(existing)
            else:
                mark = ExamMark(
                    exam_id=exam.id,
                    student_id=entry.student_id,
                    marks_obtained=entry.marks_obtained,
                    entered_by_id=teacher.id,
                    notes=entry.notes,
                    is_published=req.publish_now,
                    published_at=now_iso if req.publish_now else None,
                )
                self.db.add(mark)
                await self.db.flush()

                audit = ExamMarkAuditEntry(
                    exam_mark_id=mark.id,
                    actor_id=user.id,
                    previous_marks=None,
                    new_marks=entry.marks_obtained,
                    reason="Initial marks entry.",
                )
                self.db.add(audit)
                results.append(mark)

        if req.publish_now:
            await self._notify_marks_published(exam, cg)

        await self.db.commit()
        return [await self._format_mark_response(m) for m in results]

    async def publish_exam_marks(
        self, teacher: TeacherProfile, user: User, exam_id: str
    ) -> dict:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        cg = await self._get_teacher_class_access(teacher.id, exam.class_group_id)

        now_iso = datetime.now(timezone.utc).isoformat()
        stmt = select(ExamMark).where(ExamMark.exam_id == exam.id)
        marks = (await self.db.execute(stmt)).scalars().all()

        published_count = 0
        for m in marks:
            if not m.is_published:
                m.is_published = True
                m.published_at = now_iso
                published_count += 1

        await self._notify_marks_published(exam, cg)
        await self.db.commit()

        return {
            "exam_id": exam.id,
            "exam_name": exam.name,
            "total_marks_records": len(marks),
            "newly_published_count": published_count,
            "published_at": now_iso,
        }

    async def correct_mark(
        self,
        teacher: TeacherProfile,
        user: User,
        mark_id: str,
        req: ExamMarkCorrectionRequest,
    ) -> ExamMarkResponse:
        stmt = (
            select(ExamMark)
            .where(ExamMark.id == mark_id)
            .options(joinedload(ExamMark.exam))
        )
        mark = (await self.db.execute(stmt)).scalar_one_or_none()
        if not mark:
            raise HTTPException(status_code=404, detail="Mark record not found.")

        cg = await self._get_teacher_class_access(teacher.id, mark.exam.class_group_id)

        # Numerical bounds validation
        if req.marks_obtained < Decimal("0"):
            raise HTTPException(
                status_code=422, detail="Marks obtained cannot be negative."
            )
        if req.marks_obtained > mark.exam.max_marks:
            raise HTTPException(
                status_code=422,
                detail=f"Marks obtained ({req.marks_obtained}) cannot exceed maximum marks ({mark.exam.max_marks}).",
            )

        # Audit requirement: If marks are already published, require explicit reason
        if mark.is_published:
            if not req.reason or not req.reason.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="An explicit reason is mandatory when correcting published marks.",
                )

        prev = mark.marks_obtained
        mark.marks_obtained = req.marks_obtained
        if req.notes is not None:
            mark.notes = req.notes
        mark.entered_by_id = teacher.id

        audit = ExamMarkAuditEntry(
            exam_mark_id=mark.id,
            actor_id=user.id,
            previous_marks=prev,
            new_marks=req.marks_obtained,
            reason=req.reason.strip() if req.reason else "Marks updated.",
        )
        self.db.add(audit)
        await self.db.commit()
        await self.db.refresh(mark)
        return await self._format_mark_response(mark)

    async def get_exam_marks(self, exam_id: str, user: User) -> List[ExamMarkResponse]:
        exam = await self.db.get(Exam, exam_id)
        if not exam:
            raise HTTPException(status_code=404, detail="Exam not found.")

        if user.role == "teacher":
            await self._get_teacher_class_access(user.teacher_profile.id, exam.class_group_id)
            stmt = (
                select(ExamMark)
                .where(ExamMark.exam_id == exam.id)
                .options(
                    joinedload(ExamMark.student),
                    joinedload(ExamMark.entered_by),
                    joinedload(ExamMark.exam),
                    selectinload(ExamMark.audit_entries).selectinload(ExamMarkAuditEntry.actor),
                )
            )
            marks = (await self.db.execute(stmt)).scalars().all()
            return [await self._format_mark_response(m) for m in marks]
        else:
            # Student can only view their own mark, and ONLY if published
            await self._verify_student_enrolled(user.student_profile.id, exam.class_group_id)
            stmt = (
                select(ExamMark)
                .where(
                    ExamMark.exam_id == exam.id,
                    ExamMark.student_id == user.student_profile.id,
                    ExamMark.is_published == True,
                )
                .options(
                    joinedload(ExamMark.student),
                    joinedload(ExamMark.entered_by),
                    joinedload(ExamMark.exam),
                    selectinload(ExamMark.audit_entries),
                )
            )
            mark = (await self.db.execute(stmt)).scalar_one_or_none()
            if not mark:
                return []
            return [await self._format_mark_response(mark)]

    async def get_mark_audits(
        self, mark_id: str, user: User
    ) -> List[ExamMarkAuditResponse]:
        stmt = (
            select(ExamMark)
            .where(ExamMark.id == mark_id)
            .options(joinedload(ExamMark.exam))
        )
        mark = (await self.db.execute(stmt)).scalar_one_or_none()
        if not mark:
            raise HTTPException(status_code=404, detail="Exam mark record not found.")

        if user.role == "teacher":
            await self._get_teacher_class_access(user.teacher_profile.id, mark.exam.class_group_id)
        else:
            if mark.student_id != user.student_profile.id or not mark.is_published:
                raise HTTPException(status_code=403, detail="Access denied.")

        stmt_audits = (
            select(ExamMarkAuditEntry)
            .where(ExamMarkAuditEntry.exam_mark_id == mark.id)
            .options(
                joinedload(ExamMarkAuditEntry.actor).joinedload(User.teacher_profile),
                joinedload(ExamMarkAuditEntry.actor).joinedload(User.student_profile),
            )
            .order_by(ExamMarkAuditEntry.created_at.asc())
        )
        audits = (await self.db.execute(stmt_audits)).scalars().all()

        return [
            ExamMarkAuditResponse(
                id=a.id,
                exam_mark_id=a.exam_mark_id,
                actor_id=a.actor_id,
                actor_name=get_user_display_name(a.actor) if a.actor else "System",
                previous_marks=a.previous_marks,
                new_marks=a.new_marks,
                reason=a.reason,
                created_at=a.created_at.isoformat() if a.created_at else "",
            )
            for a in audits
        ]

    # ── Performance Summaries & Trend Analysis ───────────────────────────────

    async def get_student_exam_history(
        self, student_id: str, user: User
    ) -> StudentExamHistoryResponse:
        """
        Produce subject-wise exam history and performance trends over time:
        - Only published marks are included.
        - Comparable assessments normalized to percentage: (marks / max_marks) * 100.
        - Calculates average, min, max, improvement delta, and trend points.
        """
        # Permission check
        if user.role == "student" and user.student_profile.id != student_id:
            raise HTTPException(status_code=403, detail="Cannot view another student's exam history.")

        student = await self.db.get(StudentProfile, student_id)
        if not student:
            raise HTTPException(status_code=404, detail="Student not found.")

        stmt = (
            select(ExamMark)
            .join(Exam, Exam.id == ExamMark.exam_id)
            .where(
                ExamMark.student_id == student_id,
                ExamMark.is_published == True,
            )
            .options(joinedload(ExamMark.exam))
            .order_by(Exam.exam_date.asc(), Exam.created_at.asc())
        )
        marks = (await self.db.execute(stmt)).scalars().all()

        if not marks:
            return StudentExamHistoryResponse(
                student_id=student.id,
                student_name=student.full_name,
                student_public_id=student.public_id,
                total_assessments=0,
                overall_average_percentage=None,
                subjects=[],
            )

        # Group by subject
        subject_marks: Dict[str, List[Tuple[ExamMark, Decimal]]] = {}
        all_percentages: List[Decimal] = []

        for m in marks:
            subj = m.exam.subject or "General"
            # Normalize to 0-100% scale
            pct = Decimal(round((float(m.marks_obtained) / float(m.exam.max_marks)) * 100.0, 2))
            all_percentages.append(pct)
            if subj not in subject_marks:
                subject_marks[subj] = []
            subject_marks[subj].append((m, pct))

        subject_summaries: List[SubjectPerformanceSummary] = []

        for subj, items in subject_marks.items():
            pcts = [item[1] for item in items]
            avg_pct = Decimal(round(float(sum(pcts)) / float(len(pcts)), 2))
            high_pct = max(pcts)
            low_pct = min(pcts)
            improvement = (pcts[-1] - pcts[0]) if len(pcts) >= 2 else None

            points: List[SubjectTrendPoint] = []
            prev_pct: Optional[Decimal] = None
            for m_obj, p_val in items:
                diff = (p_val - prev_pct) if prev_pct is not None else None
                points.append(
                    SubjectTrendPoint(
                        exam_id=m_obj.exam.id,
                        exam_name=m_obj.exam.name,
                        exam_date=m_obj.exam.exam_date,
                        marks_obtained=m_obj.marks_obtained,
                        max_marks=m_obj.exam.max_marks,
                        normalized_percentage=p_val,
                        change_from_previous=diff,
                    )
                )
                prev_pct = p_val

            subject_summaries.append(
                SubjectPerformanceSummary(
                    subject=subj,
                    sample_count=len(items),
                    average_percentage=avg_pct,
                    highest_percentage=high_pct,
                    lowest_percentage=low_pct,
                    overall_improvement=improvement,
                    trend_points=points,
                )
            )

        overall_avg = Decimal(round(float(sum(all_percentages)) / float(len(all_percentages)), 2))

        return StudentExamHistoryResponse(
            student_id=student.id,
            student_name=student.full_name,
            student_public_id=student.public_id,
            total_assessments=len(marks),
            overall_average_percentage=overall_avg,
            subjects=subject_summaries,
        )

    # ── Assignment Management ────────────────────────────────────────────────

    async def create_assignment(
        self, teacher: TeacherProfile, user: User, req: AssignmentCreateRequest
    ) -> AssignmentResponse:
        cg = await self._get_teacher_class_access(teacher.id, req.class_group_id)

        now_iso = datetime.now(timezone.utc).isoformat()
        assign_status = AssignmentState.published.value if req.publish else AssignmentState.draft.value
        published_at = now_iso if req.publish else None

        assignment = Assignment(
            class_group_id=req.class_group_id,
            created_by_id=teacher.id,
            title=req.title.strip(),
            description=req.description,
            subject=req.subject or cg.subject,
            due_date=req.due_date,
            due_time=req.due_time or "23:59",
            max_marks=req.max_marks,
            status=assign_status,
            attachment_title=req.attachment_title,
            attachment_url=req.attachment_url,
            published_at=published_at,
            is_active=True,
        )
        self.db.add(assignment)
        await self.db.flush()

        if req.publish:
            await self._init_assignment_submissions(assignment, cg)

        await self.db.commit()
        await self.db.refresh(assignment)
        return await self._format_assignment_response(assignment)

    async def update_assignment(
        self, teacher: TeacherProfile, user: User, assignment_id: str, req: AssignmentUpdateRequest
    ) -> AssignmentResponse:
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        await self._get_teacher_class_access(teacher.id, assignment.class_group_id)

        if req.title is not None:
            assignment.title = req.title.strip()
        if req.description is not None:
            assignment.description = req.description
        if req.subject is not None:
            assignment.subject = req.subject
        if req.due_date is not None:
            assignment.due_date = req.due_date
        if req.due_time is not None:
            assignment.due_time = req.due_time
        if req.max_marks is not None:
            assignment.max_marks = req.max_marks
        if req.attachment_title is not None:
            assignment.attachment_title = req.attachment_title
        if req.attachment_url is not None:
            assignment.attachment_url = req.attachment_url

        await self.db.commit()
        await self.db.refresh(assignment)
        return await self._format_assignment_response(assignment)

    async def publish_assignment(
        self, teacher: TeacherProfile, user: User, assignment_id: str
    ) -> AssignmentResponse:
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        cg = await self._get_teacher_class_access(teacher.id, assignment.class_group_id)

        assignment.status = AssignmentState.published.value
        assignment.published_at = datetime.now(timezone.utc).isoformat()

        await self._init_assignment_submissions(assignment, cg)
        await self.db.commit()
        await self.db.refresh(assignment)
        return await self._format_assignment_response(assignment)

    async def close_assignment(
        self, teacher: TeacherProfile, user: User, assignment_id: str
    ) -> AssignmentResponse:
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        await self._get_teacher_class_access(teacher.id, assignment.class_group_id)

        assignment.status = AssignmentState.closed.value
        assignment.is_active = False

        # Mark all pending submissions as missed/overdue
        stmt = select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == assignment.id,
            AssignmentSubmission.status == AssignmentStatus.pending.value,
        )
        pendings = (await self.db.execute(stmt)).scalars().all()
        for p in pendings:
            p.status = AssignmentStatus.missed.value

        await self.db.commit()
        await self.db.refresh(assignment)
        return await self._format_assignment_response(assignment)

    async def submit_assignment(
        self, student: StudentProfile, user: User, assignment_id: str, req: AssignmentSubmissionRequest
    ) -> AssignmentSubmissionResponse:
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        await self._verify_student_enrolled(student.id, assignment.class_group_id)

        if assignment.status != AssignmentState.published.value or not assignment.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This assignment is not currently open for submissions.",
            )

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        # Check late status
        is_late = False
        if assignment.due_date:
            due_str = f"{assignment.due_date}T{assignment.due_time or '23:59'}:00+00:00"
            try:
                due_dt = datetime.fromisoformat(due_str)
                if now > due_dt:
                    is_late = True
            except ValueError:
                pass

        final_status = AssignmentStatus.late_submitted.value if is_late else AssignmentStatus.submitted.value

        stmt = select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == assignment.id,
            AssignmentSubmission.student_id == student.id,
        )
        sub = (await self.db.execute(stmt)).scalar_one_or_none()

        if sub:
            sub.status = final_status
            sub.submitted_at = now_iso
            sub.submission_content = req.submission_content
            sub.attachment_url = req.attachment_url
        else:
            sub = AssignmentSubmission(
                assignment_id=assignment.id,
                student_id=student.id,
                status=final_status,
                submitted_at=now_iso,
                submission_content=req.submission_content,
                attachment_url=req.attachment_url,
                is_completed=True,
                completed_at=now_iso,
            )
            self.db.add(sub)

        await self.db.commit()
        await self.db.refresh(sub)
        return self._format_submission_response(sub, student, assignment)

    async def toggle_personal_completion(
        self,
        student: StudentProfile,
        user: User,
        assignment_id: str,
        req: AssignmentPersonalCompleteRequest,
    ) -> AssignmentSubmissionResponse:
        """
        Personal task completion marker for a student on an assignment.
        Distinguished from formal assignment submission.
        """
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        await self._verify_student_enrolled(student.id, assignment.class_group_id)

        now_iso = datetime.now(timezone.utc).isoformat()
        stmt = select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == assignment.id,
            AssignmentSubmission.student_id == student.id,
        )
        sub = (await self.db.execute(stmt)).scalar_one_or_none()

        if sub:
            sub.is_completed = req.is_completed
            sub.completed_at = now_iso if req.is_completed else None
            # If student marks complete but had not formally submitted, reflect in status
            if req.is_completed and sub.status == AssignmentStatus.pending.value:
                sub.status = AssignmentStatus.completed.value
            elif not req.is_completed and sub.status == AssignmentStatus.completed.value:
                sub.status = AssignmentStatus.pending.value
        else:
            sub = AssignmentSubmission(
                assignment_id=assignment.id,
                student_id=student.id,
                status=AssignmentStatus.completed.value if req.is_completed else AssignmentStatus.pending.value,
                is_completed=req.is_completed,
                completed_at=now_iso if req.is_completed else None,
            )
            self.db.add(sub)

        await self.db.commit()
        await self.db.refresh(sub)
        return self._format_submission_response(sub, student, assignment)

    async def grade_submission(
        self,
        teacher: TeacherProfile,
        user: User,
        assignment_id: str,
        student_id: str,
        req: AssignmentGradeRequest,
    ) -> AssignmentSubmissionResponse:
        assignment = await self.db.get(Assignment, assignment_id)
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

        await self._get_teacher_class_access(teacher.id, assignment.class_group_id)

        if assignment.max_marks is not None and req.marks_obtained > assignment.max_marks:
            raise HTTPException(
                status_code=422,
                detail=f"Marks awarded ({req.marks_obtained}) cannot exceed assignment max marks ({assignment.max_marks}).",
            )

        stmt = select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == assignment.id,
            AssignmentSubmission.student_id == student_id,
        )
        sub = (await self.db.execute(stmt)).scalar_one_or_none()
        if not sub:
            raise HTTPException(status_code=404, detail="Submission record not found for student.")

        sub.marks_obtained = req.marks_obtained
        sub.feedback = req.feedback

        # Notify student of graded assignment
        student = await self.db.get(StudentProfile, student_id)
        if student and student.user_id:
            self.db.add(
                Notification(
                    recipient_id=student.user_id,
                    category=NotificationCategory.assignment,
                    title=f"Assignment Graded: {assignment.title}",
                    body=f"Your submission for '{assignment.title}' received {req.marks_obtained} marks.",
                    action_reference=f"assignment:{assignment.id}",
                )
            )

        await self.db.commit()
        await self.db.refresh(sub)
        return self._format_submission_response(sub, student, assignment)

    async def list_assignments(
        self,
        user: User,
        class_group_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AssignmentResponse]:
        stmt = (
            select(Assignment)
            .options(
                joinedload(Assignment.class_group),
                joinedload(Assignment.created_by),
                selectinload(Assignment.submissions),
            )
            .order_by(Assignment.due_date.asc())
        )

        if user.role == "teacher":
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == user.teacher_profile.id)
            accessible = (await self.db.execute(stmt_owned)).scalars().all()
            if not accessible:
                return []
            stmt = stmt.where(Assignment.class_group_id.in_(accessible))
            if status_filter:
                stmt = stmt.where(Assignment.status == status_filter)
        else:
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == user.student_profile.id,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()
            if not enrolled_ids:
                return []
            stmt = stmt.where(
                Assignment.class_group_id.in_(enrolled_ids),
                Assignment.status != AssignmentState.draft.value,
            )

        if class_group_id:
            stmt = stmt.where(Assignment.class_group_id == class_group_id)
        if subject:
            stmt = stmt.where(Assignment.subject == subject)

        stmt = stmt.limit(limit).offset(offset)
        assignments = (await self.db.execute(stmt)).scalars().all()

        current_student_id = user.student_profile.id if user.role == "student" else None
        return [await self._format_assignment_response(a, current_student_id) for a in assignments]

    async def get_assignment_counts(self, user: User) -> AssignmentCountsResponse:
        """Dashboard counts for pending, submitted, and overdue assignments."""
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")

        if user.role == "teacher":
            stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == user.teacher_profile.id)
            accessible = (await self.db.execute(stmt_owned)).scalars().all()
            if not accessible:
                return AssignmentCountsResponse(
                    total_active=0, pending_count=0, submitted_count=0, completed_count=0, overdue_count=0
                )

            stmt_assigns = select(Assignment).where(
                Assignment.class_group_id.in_(accessible),
                Assignment.is_active == True,
            ).options(selectinload(Assignment.submissions))
            assigns = (await self.db.execute(stmt_assigns)).scalars().all()

            total_active = len(assigns)
            pending_count = 0
            submitted_count = 0
            completed_count = 0
            overdue_count = 0

            for a in assigns:
                for sub in a.submissions:
                    st_val = sub.status.value if hasattr(sub.status, "value") else str(sub.status)
                    if st_val in ("submitted", "late_submitted"):
                        submitted_count += 1
                    elif sub.is_completed or st_val == "completed":
                        completed_count += 1
                    elif st_val == "pending":
                        if a.due_date and a.due_date < today:
                            overdue_count += 1
                        else:
                            pending_count += 1

            return AssignmentCountsResponse(
                total_active=total_active,
                pending_count=pending_count,
                submitted_count=submitted_count,
                completed_count=completed_count,
                overdue_count=overdue_count,
            )
        else:
            # Student view
            sid = user.student_profile.id
            stmt_enrolled = select(ClassMembership.class_group_id).where(
                ClassMembership.student_id == sid,
                ClassMembership.status == MembershipStatus.active,
            )
            enrolled = (await self.db.execute(stmt_enrolled)).scalars().all()
            if not enrolled:
                return AssignmentCountsResponse(
                    total_active=0, pending_count=0, submitted_count=0, completed_count=0, overdue_count=0
                )

            stmt_assigns = select(Assignment).where(
                Assignment.class_group_id.in_(enrolled),
                Assignment.status == AssignmentState.published.value,
                Assignment.is_active == True,
            ).options(
                selectinload(Assignment.submissions).options(joinedload(AssignmentSubmission.student))
            )
            assigns = (await self.db.execute(stmt_assigns)).scalars().all()

            total_active = len(assigns)
            pending_count = 0
            submitted_count = 0
            completed_count = 0
            overdue_count = 0

            for a in assigns:
                user_sub = next((s for s in a.submissions if s.student_id == sid), None)
                if not user_sub:
                    if a.due_date and a.due_date < today:
                        overdue_count += 1
                    else:
                        pending_count += 1
                else:
                    st_val = user_sub.status.value if hasattr(user_sub.status, "value") else str(user_sub.status)
                    if st_val in ("submitted", "late_submitted"):
                        submitted_count += 1
                    elif user_sub.is_completed or st_val == "completed":
                        completed_count += 1
                    elif a.due_date and a.due_date < today:
                        overdue_count += 1
                    else:
                        pending_count += 1

            return AssignmentCountsResponse(
                total_active=total_active,
                pending_count=pending_count,
                submitted_count=submitted_count,
                completed_count=completed_count,
                overdue_count=overdue_count,
            )

    async def get_upcoming_assignments(self, user: User) -> List[AssignmentResponse]:
        """Student dashboard list for upcoming and pending assignments."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if user.role != "student":
            return []

        sid = user.student_profile.id
        stmt_enrolled = select(ClassMembership.class_group_id).where(
            ClassMembership.student_id == sid,
            ClassMembership.status == MembershipStatus.active,
        )
        enrolled_ids = (await self.db.execute(stmt_enrolled)).scalars().all()
        if not enrolled_ids:
            return []

        stmt = (
            select(Assignment)
            .where(
                Assignment.class_group_id.in_(enrolled_ids),
                Assignment.status == AssignmentState.published.value,
                Assignment.is_active == True,
                Assignment.due_date >= today,
            )
            .options(
                joinedload(Assignment.class_group),
                joinedload(Assignment.created_by),
                selectinload(Assignment.submissions),
            )
            .order_by(Assignment.due_date.asc(), Assignment.due_time.asc())
        )
        assigns = (await self.db.execute(stmt)).scalars().all()

        uncompleted = []
        for a in assigns:
            user_sub = next((s for s in a.submissions if s.student_id == sid), None)
            if not user_sub or (not user_sub.is_completed and user_sub.status not in (AssignmentStatus.submitted, AssignmentStatus.late_submitted)):
                uncompleted.append(await self._format_assignment_response(a, current_student_id=sid))

        return uncompleted

    # ── Notification & Internal Helpers ──────────────────────────────────────

    async def _notify_exam_published(self, exam: Exam, class_group: ClassGroup):
        stmt = select(StudentProfile).join(
            ClassMembership, ClassMembership.student_id == StudentProfile.id
        ).where(
            ClassMembership.class_group_id == class_group.id,
            ClassMembership.status == MembershipStatus.active,
        )
        students = (await self.db.execute(stmt)).scalars().all()
        for s in students:
            if s.user_id:
                self.db.add(
                    Notification(
                        recipient_id=s.user_id,
                        category=NotificationCategory.exam,
                        title=f"New Exam Scheduled: {exam.name}",
                        body=(
                            f"An exam for {class_group.name} ({exam.subject or 'General'}) has been scheduled "
                            f"on {exam.exam_date} from {exam.start_time} to {exam.end_time}."
                        ),
                        action_reference=f"exam:{exam.id}",
                    )
                )

    async def _notify_marks_published(self, exam: Exam, class_group: ClassGroup):
        stmt = (
            select(StudentProfile)
            .join(ExamMark, ExamMark.student_id == StudentProfile.id)
            .where(
                ExamMark.exam_id == exam.id,
                ExamMark.is_published == True,
            )
        )
        students = (await self.db.execute(stmt)).scalars().all()
        for s in students:
            if s.user_id:
                self.db.add(
                    Notification(
                        recipient_id=s.user_id,
                        category=NotificationCategory.exam,
                        title=f"Exam Marks Published: {exam.name}",
                        body=f"Your marks for '{exam.name}' ({exam.subject or class_group.name}) have been published.",
                        action_reference=f"exam:{exam.id}",
                    )
                )

    async def _init_assignment_submissions(self, assignment: Assignment, class_group: ClassGroup):
        stmt = select(StudentProfile).join(
            ClassMembership, ClassMembership.student_id == StudentProfile.id
        ).where(
            ClassMembership.class_group_id == class_group.id,
            ClassMembership.status == MembershipStatus.active,
        )
        students = (await self.db.execute(stmt)).scalars().all()

        for s in students:
            # Check if submission row already exists
            stmt_sub = select(AssignmentSubmission).where(
                AssignmentSubmission.assignment_id == assignment.id,
                AssignmentSubmission.student_id == s.id,
            )
            exists = (await self.db.execute(stmt_sub)).scalar_one_or_none()
            if not exists:
                sub = AssignmentSubmission(
                    assignment_id=assignment.id,
                    student_id=s.id,
                    status=AssignmentStatus.pending,
                    is_completed=False,
                )
                self.db.add(sub)

            # In-app notification
            if s.user_id:
                self.db.add(
                    Notification(
                        recipient_id=s.user_id,
                        category=NotificationCategory.assignment,
                        title=f"New Assignment: {assignment.title}",
                        body=f"A new assignment was posted for {class_group.name} due on {assignment.due_date}.",
                        action_reference=f"assignment:{assignment.id}",
                    )
                )

    async def _format_exam_response(self, exam: Exam) -> ExamResponse:
        st_val = exam.status.value if hasattr(exam.status, "value") else str(exam.status)
        cg = await self.db.get(ClassGroup, exam.class_group_id)

        created_by_name = None
        if exam.created_by_id:
            tp = await self.db.get(TeacherProfile, exam.created_by_id)
            if tp:
                created_by_name = tp.full_name

        # Count candidates & marks entered
        stmt_marks = select(func.count(ExamMark.id)).where(ExamMark.exam_id == exam.id)
        marks_count = (await self.db.execute(stmt_marks)).scalar() or 0

        stmt_candidates = select(func.count(ClassMembership.id)).where(
            ClassMembership.class_group_id == exam.class_group_id,
            ClassMembership.status == MembershipStatus.active,
        )
        candidates_count = (await self.db.execute(stmt_candidates)).scalar() or 0

        stmt_published_marks = select(ExamMark.id).where(
            ExamMark.exam_id == exam.id, ExamMark.is_published == True
        ).limit(1)
        has_published_marks = (await self.db.execute(stmt_published_marks)).scalar() is not None

        return ExamResponse(
            id=exam.id,
            class_group_id=exam.class_group_id,
            class_name=cg.name if cg else "",
            name=exam.name,
            subject=exam.subject,
            academic_term=exam.academic_term,
            exam_type=exam.exam_type.value if hasattr(exam.exam_type, "value") else str(exam.exam_type),
            max_marks=exam.max_marks,
            exam_date=exam.exam_date,
            start_time=exam.start_time,
            end_time=exam.end_time,
            venue=exam.venue,
            description=exam.description,
            status=st_val,
            is_published=(st_val == "published"),
            published_at=exam.published_at,
            created_by_name=created_by_name,
            total_candidates=candidates_count,
            marks_entered_count=marks_count,
            marks_published=has_published_marks,
            created_at=exam.created_at.isoformat() if exam.created_at else "",
        )

    async def _format_mark_response(self, mark: ExamMark) -> ExamMarkResponse:
        exam = await self.db.get(Exam, mark.exam_id)
        student = await self.db.get(StudentProfile, mark.student_id)
        pct = Decimal(round((float(mark.marks_obtained) / float(exam.max_marks)) * 100.0, 2)) if exam and exam.max_marks > 0 else Decimal("0")

        entered_by_name = None
        if mark.entered_by_id:
            tp = await self.db.get(TeacherProfile, mark.entered_by_id)
            if tp:
                entered_by_name = tp.full_name

        stmt_audits = (
            select(ExamMarkAuditEntry)
            .where(ExamMarkAuditEntry.exam_mark_id == mark.id)
            .options(
                joinedload(ExamMarkAuditEntry.actor).joinedload(User.teacher_profile),
                joinedload(ExamMarkAuditEntry.actor).joinedload(User.student_profile),
            )
            .order_by(ExamMarkAuditEntry.created_at.asc())
        )
        audits = (await self.db.execute(stmt_audits)).scalars().all()

        audit_responses = [
            ExamMarkAuditResponse(
                id=a.id,
                exam_mark_id=a.exam_mark_id,
                actor_id=a.actor_id,
                actor_name=get_user_display_name(a.actor) if a.actor else "System",
                previous_marks=a.previous_marks,
                new_marks=a.new_marks,
                reason=a.reason,
                created_at=a.created_at.isoformat() if a.created_at else "",
            )
            for a in audits
        ]

        return ExamMarkResponse(
            id=mark.id,
            exam_id=mark.exam_id,
            exam_name=exam.name if exam else "",
            subject=exam.subject if exam else "",
            student_id=mark.student_id,
            student_name=student.full_name if student else "",
            student_public_id=student.public_id if student else "",
            marks_obtained=mark.marks_obtained,
            max_marks=exam.max_marks if exam else Decimal("100"),
            percentage=pct,
            is_published=mark.is_published,
            published_at=mark.published_at,
            entered_by_name=entered_by_name,
            notes=mark.notes,
            audit_history=audit_responses,
        )

    async def _format_assignment_response(
        self, assignment: Assignment, current_student_id: Optional[str] = None
    ) -> AssignmentResponse:
        cg = await self.db.get(ClassGroup, assignment.class_group_id)
        st_val = assignment.status.value if hasattr(assignment.status, "value") else str(assignment.status)

        created_by_name = None
        if assignment.created_by_id:
            tp = await self.db.get(TeacherProfile, assignment.created_by_id)
            if tp:
                created_by_name = tp.full_name

        stmt_subs = (
            select(AssignmentSubmission)
            .where(AssignmentSubmission.assignment_id == assignment.id)
            .options(joinedload(AssignmentSubmission.student))
        )
        subs = (await self.db.execute(stmt_subs)).scalars().all()

        submitted_cnt = sum(
            1 for s in subs
            if (s.status.value if hasattr(s.status, "value") else str(s.status)) in ("submitted", "late_submitted")
        )
        completed_cnt = sum(1 for s in subs if s.is_completed)

        my_sub_resp: Optional[AssignmentSubmissionResponse] = None
        if current_student_id:
            user_sub = next((s for s in subs if s.student_id == current_student_id), None)
            if user_sub:
                st = await self.db.get(StudentProfile, user_sub.student_id)
                my_sub_resp = self._format_submission_response(user_sub, st, assignment)

        return AssignmentResponse(
            id=assignment.id,
            class_group_id=assignment.class_group_id,
            class_name=cg.name if cg else "",
            title=assignment.title,
            description=assignment.description,
            subject=assignment.subject,
            due_date=assignment.due_date,
            due_time=assignment.due_time,
            max_marks=assignment.max_marks,
            status=st_val,
            is_active=assignment.is_active,
            published_at=assignment.published_at,
            attachment_title=assignment.attachment_title,
            attachment_url=assignment.attachment_url,
            created_by_name=created_by_name,
            created_at=assignment.created_at.isoformat() if assignment.created_at else "",
            total_assigned=len(subs),
            submitted_count=submitted_cnt,
            completed_count=completed_cnt,
            my_submission=my_sub_resp,
        )

    def _format_submission_response(
        self,
        sub: AssignmentSubmission,
        student: Optional[StudentProfile],
        assignment: Assignment,
    ) -> AssignmentSubmissionResponse:
        st_val = sub.status.value if hasattr(sub.status, "value") else str(sub.status)
        return AssignmentSubmissionResponse(
            id=sub.id,
            assignment_id=sub.assignment_id,
            student_id=sub.student_id,
            student_name=student.full_name if student else "",
            student_public_id=student.public_id if student else "",
            status=st_val,
            is_completed=sub.is_completed,
            completed_at=sub.completed_at,
            submitted_at=sub.submitted_at,
            submission_content=sub.submission_content,
            attachment_url=sub.attachment_url,
            marks_obtained=sub.marks_obtained,
            max_marks=assignment.max_marks,
            feedback=sub.feedback,
        )
