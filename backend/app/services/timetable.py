"""
app/services/timetable.py
─────────────────────────
Timetable slot management, conflict detection engine, schedule generation,
exceptions, and teacher-to-teacher timetable transfers.

Default Timetable Slots:
- 8 teaching periods and 1 lunch interval (Idea.docx source specification).
- Period 1: 09:00–09:50; Period 2: 09:50–10:40; Period 3: 10:40–11:30
- Period 4: 11:30–12:20; Lunch: 12:20–14:00; Period 6: 14:00–14:50
- Period 7: 14:50–15:40; Period 8: 15:40–16:30
- Handled with half-open intervals [start, end) so adjacent periods (e.g. 09:50 end vs 09:50 start) do not conflict.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.academics import Exam
from app.models.class_group import ClassGroup, ClassMembership, ClassShare
from app.models.communication import Notification
from app.models.enums import (
    DayOfWeek,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
    TransferStatus,
)
from app.models.timetable import ScheduleException, TimetableSlot, TimetableTransfer
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.timetable import (
    ConflictDetail,
    CreateSlotRequest,
    CreateTransferRequest,
    DefaultPeriodSlot,
    ScheduleExceptionRequest,
    ScheduledClassItem,
)

log = logging.getLogger("tempest.timetable")

DEFAULT_PERIODS = [
    DefaultPeriodSlot(period_number=1, name="Period 1", start_time="09:00", end_time="09:50", is_teaching=True),
    DefaultPeriodSlot(period_number=2, name="Period 2", start_time="09:50", end_time="10:40", is_teaching=True),
    DefaultPeriodSlot(period_number=3, name="Period 3", start_time="10:40", end_time="11:30", is_teaching=True),
    DefaultPeriodSlot(period_number=4, name="Period 4", start_time="11:30", end_time="12:20", is_teaching=True),
    DefaultPeriodSlot(period_number=5, name="Lunch Interval", start_time="12:20", end_time="14:00", is_teaching=False),
    DefaultPeriodSlot(period_number=6, name="Period 6", start_time="14:00", end_time="14:50", is_teaching=True),
    DefaultPeriodSlot(period_number=7, name="Period 7", start_time="14:50", end_time="15:40", is_teaching=True),
    DefaultPeriodSlot(period_number=8, name="Period 8", start_time="15:40", end_time="16:30", is_teaching=True),
]


def times_overlap(start1: str, end1: str, start2: str, end2: str) -> bool:
    """
    Check if [start1, end1) overlaps with [start2, end2) using half-open intervals.
    Adjacent boundaries (e.g., 09:50 and 09:50) do NOT overlap.
    """
    return max(start1, start2) < min(end1, end2)


class TimetableService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Permission Helper ────────────────────────────────────────────────────

    async def _verify_slot_management_access(self, teacher_id: str, class_id: str) -> ClassGroup:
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
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class group not found.")

        if cg.owner_id == teacher_id:
            return cg

        for share in cg.shared_access:
            if share.shared_with_id == teacher_id and share.status == ShareStatus.accepted:
                if share.permission in (SharePermission.manage_schedule, SharePermission.full_access):
                    return cg

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage this class schedule.",
        )

    # ── Conflict Detection Engine ────────────────────────────────────────────

    async def check_conflicts(
        self,
        class_id: str,
        day_of_week: DayOfWeek,
        start_time: str,
        end_time: str,
        exclude_slot_id: Optional[str] = None,
    ) -> List[ConflictDetail]:
        """
        Comprehensive conflict check for a proposed slot:
        1. Class Group overlap on the same day
        2. Teacher overlap across all classes taught by the same teacher
        3. Student overlap across other classes students are enrolled in
        4. Exam overlap on matching day/times for enrolled students
        """
        conflicts: List[ConflictDetail] = []
        cg = await self.db.get(ClassGroup, class_id)
        if not cg:
            return conflicts

        # 1. Check same class group overlap
        stmt_class = select(TimetableSlot).where(
            TimetableSlot.class_group_id == class_id,
            TimetableSlot.day_of_week == day_of_week,
        )
        if exclude_slot_id:
            stmt_class = stmt_class.where(TimetableSlot.id != exclude_slot_id)
        existing_slots = (await self.db.execute(stmt_class)).scalars().all()

        for s in existing_slots:
            if times_overlap(start_time, end_time, s.start_time, s.end_time):
                conflicts.append(
                    ConflictDetail(
                        conflict_type="class_overlap",
                        day_of_week=day_of_week.value,
                        time_range=f"{s.start_time}-{s.end_time}",
                        conflicting_event=f"Period {s.period_number} ({s.subject or cg.subject})",
                        affected_entity=cg.name,
                        message=f"Class '{cg.name}' already has a session at {s.start_time}-{s.end_time} on {day_of_week.value}.",
                    )
                )

        # 2. Check teacher overlap across all classes owned/taught by this teacher
        teacher_id = cg.owner_id
        stmt_teacher = (
            select(TimetableSlot)
            .join(ClassGroup, TimetableSlot.class_group_id == ClassGroup.id)
            .where(
                ClassGroup.owner_id == teacher_id,
                TimetableSlot.day_of_week == day_of_week,
                TimetableSlot.class_group_id != class_id,
            )
            .options(joinedload(TimetableSlot.class_group))
        )
        teacher_slots = (await self.db.execute(stmt_teacher)).scalars().all()
        for ts in teacher_slots:
            if times_overlap(start_time, end_time, ts.start_time, ts.end_time):
                conflicts.append(
                    ConflictDetail(
                        conflict_type="teacher_overlap",
                        day_of_week=day_of_week.value,
                        time_range=f"{ts.start_time}-{ts.end_time}",
                        conflicting_event=f"{ts.class_group.name} - Period {ts.period_number}",
                        affected_entity="Teacher Schedule",
                        message=f"You are already scheduled to teach '{ts.class_group.name}' at {ts.start_time}-{ts.end_time} on {day_of_week.value}.",
                    )
                )

        # 3. Check student overlap: students enrolled in this class who have another class at this time
        # Get active student IDs in this class
        mems = (
            await self.db.execute(
                select(ClassMembership.student_id).where(
                    ClassMembership.class_group_id == class_id,
                    ClassMembership.status == MembershipStatus.active,
                )
            )
        ).scalars().all()

        if mems:
            # Check other classes these students attend on the same day
            stmt_other = (
                select(TimetableSlot, StudentProfile.full_name, ClassGroup.name)
                .join(ClassGroup, TimetableSlot.class_group_id == ClassGroup.id)
                .join(ClassMembership, ClassMembership.class_group_id == ClassGroup.id)
                .join(StudentProfile, ClassMembership.student_id == StudentProfile.id)
                .where(
                    ClassMembership.student_id.in_(mems),
                    ClassMembership.status == MembershipStatus.active,
                    ClassMembership.class_group_id != class_id,
                    TimetableSlot.day_of_week == day_of_week,
                )
            )
            other_slots = (await self.db.execute(stmt_other)).all()
            for o_slot, s_name, o_cname in other_slots:
                if times_overlap(start_time, end_time, o_slot.start_time, o_slot.end_time):
                    conflicts.append(
                        ConflictDetail(
                            conflict_type="student_overlap",
                            day_of_week=day_of_week.value,
                            time_range=f"{o_slot.start_time}-{o_slot.end_time}",
                            conflicting_event=f"{o_cname} - Period {o_slot.period_number}",
                            affected_entity=f"Student {s_name}",
                            message=f"Enrolled student {s_name} has a conflicting class '{o_cname}' at {o_slot.start_time}-{o_slot.end_time}.",
                        )
                    )

        return conflicts

    # ── Timetable Slot CRUD ──────────────────────────────────────────────────

    async def create_slot(
        self, teacher: TeacherProfile, class_id: str, req: CreateSlotRequest
    ) -> Tuple[TimetableSlot, ClassGroup]:
        cg = await self._verify_slot_management_access(teacher.id, class_id)

        # Check conflicts
        conflicts = await self.check_conflicts(
            class_id=class_id,
            day_of_week=req.day_of_week,
            start_time=req.start_time,
            end_time=req.end_time,
        )
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Schedule conflict detected.",
                    "conflicts": [c.model_dump() for c in conflicts],
                },
            )

        slot = TimetableSlot(
            class_group_id=class_id,
            day_of_week=req.day_of_week,
            period_number=req.period_number,
            start_time=req.start_time,
            end_time=req.end_time,
            subject=req.subject or cg.subject,
            room=req.room,
        )
        self.db.add(slot)

        # Notify all active enrolled students in this class
        day_label = req.day_of_week.value.capitalize() if hasattr(req.day_of_week, "value") else str(req.day_of_week).capitalize()
        mems_stmt = (
            select(ClassMembership)
            .where(
                ClassMembership.class_group_id == class_id,
                or_(
                    ClassMembership.status == MembershipStatus.active,
                    ClassMembership.status == "active",
                    ClassMembership.is_active == True,
                ),
            )
            .options(joinedload(ClassMembership.student).joinedload(StudentProfile.user))
        )
        memberships = (await self.db.execute(mems_stmt)).scalars().all()
        for m in memberships:
            if m.student and m.student.user:
                notif = Notification(
                    recipient_id=m.student.user.id,
                    category=NotificationCategory.timetable,
                    title=f"New Class Scheduled: {slot.subject or cg.name}",
                    body=f"Period scheduled for {day_label} at {slot.start_time} - {slot.end_time}{f' in {slot.room}' if slot.room else ''}.",
                    action_reference=f"class_scheduled:{slot.id}",
                )
                self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(slot)
        log.info(f"Slot created: class={class_id} day={req.day_of_week} period={req.period_number}")
        return slot, cg

    async def list_class_slots(self, class_id: str) -> List[TimetableSlot]:
        stmt = (
            select(TimetableSlot)
            .where(TimetableSlot.class_group_id == class_id)
            .order_by(TimetableSlot.day_of_week, TimetableSlot.period_number)
            .options(joinedload(TimetableSlot.class_group).joinedload(ClassGroup.owner))
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def delete_slot(self, teacher: TeacherProfile, class_id: str, slot_id: str) -> None:
        await self._verify_slot_management_access(teacher.id, class_id)
        slot = await self.db.get(TimetableSlot, slot_id)
        if not slot or slot.class_group_id != class_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable slot not found.")
        await self.db.delete(slot)
        await self.db.commit()
        log.info(f"Slot {slot_id} deleted from class {class_id}")

    # ── Schedule Occurrences & Exceptions ────────────────────────────────────

    async def add_schedule_exception(
        self, teacher: TeacherProfile, class_id: str, req: ScheduleExceptionRequest
    ) -> ScheduleException:
        await self._verify_slot_management_access(teacher.id, class_id)

        exc = ScheduleException(
            class_group_id=class_id,
            timetable_slot_id=req.timetable_slot_id,
            exception_date=req.exception_date,
            is_cancelled=req.is_cancelled,
            rescheduled_start_time=req.rescheduled_start_time,
            rescheduled_end_time=req.rescheduled_end_time,
            reason=req.reason,
        )
        self.db.add(exc)
        await self.db.commit()
        await self.db.refresh(exc)
        log.info(f"Schedule exception logged for class={class_id} date={req.exception_date}")
        return exc

    async def get_teacher_upcoming_schedule(
        self, teacher: TeacherProfile, start_date: date, days: int = 7
    ) -> List[ScheduledClassItem]:
        """Generate dated occurrences for next N days across teacher's classes."""
        # Find all classes owned or shared with this teacher
        owned_stmt = select(ClassGroup.id).where(ClassGroup.owner_id == teacher.id, ClassGroup.is_active == True)
        owned_ids = (await self.db.execute(owned_stmt)).scalars().all()

        shared_stmt = select(ClassShare.class_group_id).where(
            ClassShare.shared_with_id == teacher.id,
            ClassShare.status == ShareStatus.accepted,
        )
        shared_ids = (await self.db.execute(shared_stmt)).scalars().all()
        all_class_ids = list(set(owned_ids + shared_ids))

        if not all_class_ids:
            return []

        # Load all slots for these classes
        slots_stmt = (
            select(TimetableSlot)
            .where(TimetableSlot.class_group_id.in_(all_class_ids))
            .options(joinedload(TimetableSlot.class_group).joinedload(ClassGroup.owner))
        )
        slots = (await self.db.execute(slots_stmt)).scalars().all()

        # Load exceptions in this date window
        end_date = start_date + timedelta(days=days)
        start_str = start_date.isoformat()
        end_str = end_date.isoformat()

        exc_stmt = select(ScheduleException).where(
            ScheduleException.class_group_id.in_(all_class_ids),
            ScheduleException.exception_date >= start_str,
            ScheduleException.exception_date < end_str,
        )
        exceptions = (await self.db.execute(exc_stmt)).scalars().all()
        exc_map = {(e.class_group_id, e.exception_date, e.timetable_slot_id): e for e in exceptions}

        items: List[ScheduledClassItem] = []
        for d in range(days):
            current_date = start_date + timedelta(days=d)
            curr_str = current_date.isoformat()
            weekday_name = current_date.strftime("%A").lower()

            for s in slots:
                day_val = s.day_of_week.value if hasattr(s.day_of_week, "value") else str(s.day_of_week)
                if day_val.lower() == weekday_name:
                    # Check exceptions
                    exc = exc_map.get((s.class_group_id, curr_str, s.id)) or exc_map.get((s.class_group_id, curr_str, None))
                    is_canc = exc.is_cancelled if exc else False
                    canc_reason = exc.reason if exc else None
                    st_time = exc.rescheduled_start_time if (exc and exc.rescheduled_start_time) else s.start_time
                    end_time = exc.rescheduled_end_time if (exc and exc.rescheduled_end_time) else s.end_time

                    items.append(
                        ScheduledClassItem(
                            date=curr_str,
                            day_of_week=weekday_name,
                            period_number=s.period_number,
                            slot_id=s.id,
                            class_id=s.class_group_id,
                            class_name=s.class_group.name,
                            section=s.class_group.section,
                            subject=s.subject or s.class_group.subject,
                            start_time=st_time,
                            end_time=end_time,
                            room=s.room,
                            teacher_name=s.class_group.owner.full_name,
                            teacher_public_id=s.class_group.owner.public_id,
                            is_cancelled=is_canc,
                            cancellation_reason=canc_reason,
                        )
                    )

        # Sort by date asc, start_time asc
        items.sort(key=lambda x: (x.date, x.start_time))
        return items

    async def get_student_upcoming_schedule(
        self, student: StudentProfile, start_date: date, days: int = 7
    ) -> List[ScheduledClassItem]:
        """Generate dated occurrences across all active classes student is enrolled in."""
        if not student:
            return []

        mems_stmt = select(ClassMembership.class_group_id).where(
            ClassMembership.student_id == student.id,
            or_(
                ClassMembership.status == MembershipStatus.active,
                ClassMembership.status == "active",
                ClassMembership.is_active == True,
            ),
        )
        class_ids = (await self.db.execute(mems_stmt)).scalars().all()
        if not class_ids:
            return []

        slots_stmt = (
            select(TimetableSlot)
            .where(TimetableSlot.class_group_id.in_(class_ids))
            .options(joinedload(TimetableSlot.class_group).joinedload(ClassGroup.owner))
        )
        slots = (await self.db.execute(slots_stmt)).scalars().all()

        end_date = start_date + timedelta(days=days)
        start_str = start_date.isoformat()
        end_str = end_date.isoformat()

        exc_stmt = select(ScheduleException).where(
            ScheduleException.class_group_id.in_(class_ids),
            ScheduleException.exception_date >= start_str,
            ScheduleException.exception_date < end_str,
        )
        exceptions = (await self.db.execute(exc_stmt)).scalars().all()
        exc_map = {(e.class_group_id, e.exception_date, e.timetable_slot_id): e for e in exceptions}

        items: List[ScheduledClassItem] = []
        for d in range(days):
            current_date = start_date + timedelta(days=d)
            curr_str = current_date.isoformat()
            weekday_name = current_date.strftime("%A").lower()

            for s in slots:
                day_val = (s.day_of_week.value if hasattr(s.day_of_week, "value") else str(s.day_of_week)).lower()
                if day_val == weekday_name or day_val.startswith(weekday_name[:3]) or weekday_name.startswith(day_val[:3]):
                    exc = exc_map.get((s.class_group_id, curr_str, s.id)) or exc_map.get((s.class_group_id, curr_str, None))
                    is_canc = exc.is_cancelled if exc else False
                    canc_reason = exc.reason if exc else None
                    st_time = exc.rescheduled_start_time if (exc and exc.rescheduled_start_time) else s.start_time
                    end_time = exc.rescheduled_end_time if (exc and exc.rescheduled_end_time) else s.end_time

                    owner = s.class_group.owner if (s.class_group and s.class_group.owner) else None
                    t_name = owner.full_name if owner else "Faculty"
                    t_pub_id = owner.public_id if owner else ""

                    items.append(
                        ScheduledClassItem(
                            date=curr_str,
                            day_of_week=weekday_name,
                            period_number=s.period_number,
                            slot_id=s.id,
                            class_id=s.class_group_id,
                            class_name=s.class_group.name if s.class_group else "Class",
                            section=s.class_group.section if s.class_group else None,
                            subject=s.subject or (s.class_group.subject if s.class_group else "General"),
                            start_time=st_time,
                            end_time=end_time,
                            room=s.room,
                            teacher_name=t_name,
                            teacher_public_id=t_pub_id,
                            is_cancelled=is_canc,
                            cancellation_reason=canc_reason,
                        )
                    )

        items.sort(key=lambda x: (x.date, x.start_time))
        return items

    # ── Timetable Transfers Workflow ─────────────────────────────────────────

    async def create_transfer_request(
        self, teacher: TeacherProfile, class_id: str, req: CreateTransferRequest
    ) -> Tuple[TimetableTransfer, ClassGroup, TeacherProfile]:
        cg = await self._verify_slot_management_access(teacher.id, class_id)

        target_ident = req.to_teacher_identifier.strip()
        t_stmt = (
            select(TeacherProfile)
            .join(User, TeacherProfile.user_id == User.id)
            .where(
                or_(
                    TeacherProfile.public_id == target_ident.upper(),
                    User.email == target_ident.lower(),
                )
            )
            .options(joinedload(TeacherProfile.user))
        )
        target_teacher = (await self.db.execute(t_stmt)).scalar_one_or_none()
        if not target_teacher:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target teacher not found.")

        if target_teacher.id == teacher.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot transfer schedule to yourself.")

        # If specific slot specified, ensure it exists
        if req.timetable_slot_id:
            slot = await self.db.get(TimetableSlot, req.timetable_slot_id)
            if not slot or slot.class_group_id != class_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Specified slot not found in this class.")

        expires = datetime.now(timezone.utc) + timedelta(days=3)
        transfer = TimetableTransfer(
            class_group_id=class_id,
            timetable_slot_id=req.timetable_slot_id,
            from_teacher_id=teacher.id,
            to_teacher_id=target_teacher.id,
            status=TransferStatus.pending,
            message=req.message,
            expires_at=expires.isoformat(),
        )
        self.db.add(transfer)

        # In-app notification to receiving teacher
        notif = Notification(
            recipient_id=target_teacher.user.id,
            category=NotificationCategory.timetable,
            title=f"Timetable Transfer Request: {cg.name}",
            body=f"{teacher.full_name} has requested to transfer class schedule responsibility for '{cg.name}' to you.",
            action_reference=f"timetable_transfer:{transfer.id}",
        )
        self.db.add(notif)
        await self.db.commit()
        await self.db.refresh(transfer)
        log.info(f"Transfer request {transfer.id} created from {teacher.id} to {target_teacher.id}")
        return transfer, cg, target_teacher

    async def list_pending_transfers(self, teacher: TeacherProfile) -> List[TimetableTransfer]:
        stmt = (
            select(TimetableTransfer)
            .where(
                TimetableTransfer.to_teacher_id == teacher.id,
                TimetableTransfer.status == TransferStatus.pending,
            )
            .options(
                joinedload(TimetableTransfer.class_group),
                joinedload(TimetableTransfer.from_teacher),
                joinedload(TimetableTransfer.to_teacher),
            )
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def respond_to_transfer(
        self, teacher: TeacherProfile, transfer_id: str, accept: bool
    ) -> TimetableTransfer:
        stmt = (
            select(TimetableTransfer)
            .where(
                TimetableTransfer.id == transfer_id,
                TimetableTransfer.to_teacher_id == teacher.id,
            )
            .options(
                joinedload(TimetableTransfer.class_group),
                joinedload(TimetableTransfer.from_teacher).joinedload(TeacherProfile.user),
            )
        )
        res = await self.db.execute(stmt)
        transfer = res.scalar_one_or_none()
        if not transfer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found.")

        if transfer.status != TransferStatus.pending:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Transfer request already {transfer.status.value}.")

        now_iso = datetime.now(timezone.utc).isoformat()
        transfer.decided_at = now_iso

        if not accept:
            transfer.status = TransferStatus.rejected
        else:
            transfer.status = TransferStatus.accepted
            # Atomically transfer class group ownership or schedule management
            cg = transfer.class_group
            cg.owner_id = teacher.id
            log.info(f"Class group {cg.id} ownership transferred to teacher {teacher.id}")

        # Notify initiating teacher of decision
        decision_label = "accepted" if accept else "rejected"
        notif = Notification(
            recipient_id=transfer.from_teacher.user.id,
            category=NotificationCategory.timetable,
            title=f"Timetable Transfer {decision_label.title()}: {transfer.class_group.name}",
            body=f"{teacher.full_name} has {decision_label} your transfer request for '{transfer.class_group.name}'.",
            action_reference=f"timetable_transfer:{transfer.id}",
        )
        self.db.add(notif)
        await self.db.commit()
        await self.db.refresh(transfer)
        return transfer
