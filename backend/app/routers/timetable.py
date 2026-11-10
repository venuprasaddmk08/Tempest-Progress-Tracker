"""
app/routers/timetable.py
────────────────────────
API endpoints for timetable slots, conflict previews, schedules, and transfers.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.enums import DayOfWeek
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.timetable import (
    ConflictCheckResponse,
    CreateSlotRequest,
    CreateTransferRequest,
    DefaultPeriodSlot,
    ScheduleExceptionRequest,
    ScheduleExceptionResponse,
    ScheduledClassItem,
    SlotResponse,
    TransferResponse,
)
from app.services.timetable import DEFAULT_PERIODS, TimetableService

router = APIRouter(prefix="/timetable", tags=["Timetable & Scheduling"])


# ── Default Slots & Configuration ────────────────────────────────────────────

@router.get("/defaults", response_model=List[DefaultPeriodSlot])
async def get_default_periods():
    """Returns the 8 teaching periods and lunch interval defined in Idea.docx."""
    return DEFAULT_PERIODS


# ── Conflict Detection ───────────────────────────────────────────────────────

@router.get("/conflicts", response_model=ConflictCheckResponse)
async def preview_conflicts(
    class_id: str = Query(...),
    day_of_week: DayOfWeek = Query(...),
    start_time: str = Query(..., pattern=r"^\d{2}:\d{2}$"),
    end_time: str = Query(..., pattern=r"^\d{2}:\d{2}$"),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    conflicts = await service.check_conflicts(
        class_id=class_id,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
    )
    return ConflictCheckResponse(has_conflicts=len(conflicts) > 0, conflicts=conflicts)


# ── Slot Management ──────────────────────────────────────────────────────────

@router.post("/classes/{class_id}/slots", response_model=SlotResponse, status_code=status.HTTP_201_CREATED)
async def create_slot(
    class_id: str,
    req: CreateSlotRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    slot, cg = await service.create_slot(user.teacher_profile, class_id, req)
    return SlotResponse(
        id=slot.id,
        class_group_id=slot.class_group_id,
        class_name=cg.name,
        day_of_week=slot.day_of_week,
        period_number=slot.period_number,
        subject=slot.subject or cg.subject,
        start_time=slot.start_time,
        end_time=slot.end_time,
        room=slot.room,
        teacher_name=user.teacher_profile.full_name,
    )


@router.get("/classes/{class_id}/slots", response_model=List[SlotResponse])
async def list_class_slots(
    class_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    slots = await service.list_class_slots(class_id)
    return [
        SlotResponse(
            id=s.id,
            class_group_id=s.class_group_id,
            class_name=s.class_group.name,
            day_of_week=s.day_of_week,
            period_number=s.period_number,
            subject=s.subject or s.class_group.subject,
            start_time=s.start_time,
            end_time=s.end_time,
            room=s.room,
            teacher_name=s.class_group.owner.full_name,
        )
        for s in slots
    ]


@router.delete("/classes/{class_id}/slots/{slot_id}", status_code=status.HTTP_200_OK)
async def delete_slot(
    class_id: str,
    slot_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    await service.delete_slot(user.teacher_profile, class_id, slot_id)
    return {"message": "Timetable slot deleted."}


# ── Schedule Occurrences & Exceptions ────────────────────────────────────────

@router.get("/teacher/upcoming", response_model=List[ScheduledClassItem])
async def get_teacher_upcoming_schedule(
    start_date: Optional[date] = Query(None, description="Start date; defaults to today"),
    days: int = Query(7, ge=1, le=30),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    teacher = user.teacher_profile
    if not teacher:
        from sqlalchemy import select
        stmt = select(TeacherProfile).where(TeacherProfile.user_id == user.id)
        teacher = (await db.execute(stmt)).scalar_one_or_none()
        if not teacher:
            return []
    start = start_date or date.today()
    return await service.get_teacher_upcoming_schedule(teacher, start, days=days)


@router.get("/student/upcoming", response_model=List[ScheduledClassItem])
async def get_student_upcoming_schedule(
    start_date: Optional[date] = Query(None, description="Start date; defaults to today"),
    days: int = Query(7, ge=1, le=30),
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    student = user.student_profile
    if not student:
        from sqlalchemy import select
        stmt = select(StudentProfile).where(StudentProfile.user_id == user.id)
        student = (await db.execute(stmt)).scalar_one_or_none()
        if not student:
            return []
    start = start_date or date.today()
    return await service.get_student_upcoming_schedule(student, start, days=days)


@router.post("/classes/{class_id}/exceptions", response_model=ScheduleExceptionResponse, status_code=status.HTTP_201_CREATED)
async def add_schedule_exception(
    class_id: str,
    req: ScheduleExceptionRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    exc = await service.add_schedule_exception(user.teacher_profile, class_id, req)
    return ScheduleExceptionResponse(
        id=exc.id,
        class_group_id=exc.class_group_id,
        timetable_slot_id=exc.timetable_slot_id,
        exception_date=exc.exception_date,
        is_cancelled=exc.is_cancelled,
        rescheduled_start_time=exc.rescheduled_start_time,
        rescheduled_end_time=exc.rescheduled_end_time,
        reason=exc.reason,
    )


# ── Timetable Transfers ──────────────────────────────────────────────────────

@router.post("/classes/{class_id}/transfers", response_model=TransferResponse, status_code=status.HTTP_201_CREATED)
async def create_transfer(
    class_id: str,
    req: CreateTransferRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    trans, cg, target_t = await service.create_transfer_request(user.teacher_profile, class_id, req)
    return TransferResponse(
        id=trans.id,
        class_group_id=trans.class_group_id,
        class_name=cg.name,
        timetable_slot_id=trans.timetable_slot_id,
        from_teacher_id=trans.from_teacher_id,
        from_teacher_name=user.teacher_profile.full_name,
        to_teacher_id=trans.to_teacher_id,
        to_teacher_name=target_t.full_name,
        status=trans.status,
        message=trans.message,
        created_at=trans.created_at.isoformat() if hasattr(trans.created_at, "isoformat") else str(trans.created_at),
        decided_at=trans.decided_at,
        expires_at=trans.expires_at,
    )


@router.get("/transfers/pending", response_model=List[TransferResponse])
async def list_pending_transfers(
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    transfers = await service.list_pending_transfers(user.teacher_profile)
    return [
        TransferResponse(
            id=t.id,
            class_group_id=t.class_group_id,
            class_name=t.class_group.name,
            timetable_slot_id=t.timetable_slot_id,
            from_teacher_id=t.from_teacher_id,
            from_teacher_name=t.from_teacher.full_name,
            to_teacher_id=t.to_teacher_id,
            to_teacher_name=t.to_teacher.full_name,
            status=t.status,
            message=t.message,
            created_at=t.created_at.isoformat() if hasattr(t.created_at, "isoformat") else str(t.created_at),
            decided_at=t.decided_at,
            expires_at=t.expires_at,
        )
        for t in transfers
    ]


@router.post("/transfers/{transfer_id}/accept", status_code=status.HTTP_200_OK)
async def accept_transfer(
    transfer_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    await service.respond_to_transfer(user.teacher_profile, transfer_id, accept=True)
    return {"message": "Timetable transfer accepted. Ownership updated."}


@router.post("/transfers/{transfer_id}/reject", status_code=status.HTTP_200_OK)
async def reject_transfer(
    transfer_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = TimetableService(db)
    await service.respond_to_transfer(user.teacher_profile, transfer_id, accept=False)
    return {"message": "Timetable transfer rejected."}
