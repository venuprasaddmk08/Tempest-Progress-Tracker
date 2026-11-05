"""
app/services/leave.py
─────────────────────
Service layer for student leave requests, teacher decisions,
authoritative lifecycle deadlines (10h teacher response, 2h review window, 24h max),
idempotent sweep background job, post-leave absence checks, and audit history.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.attendance import (
    AttendanceRecord,
    AttendanceSession,
    LeaveAuditEntry,
    LeaveRequest,
)
from app.models.class_group import ClassGroup, ClassMembership, ClassShare
from app.models.communication import Notification
from app.models.enums import (
    AttendanceState,
    LeaveStatus,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
)
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.leave import (
    CreateLeaveRequest,
    LeaveAuditEntryResponse,
    LeaveDecisionRequest,
    LeaveRequestResponse,
    PostLeaveCheckResult,
)
from app.services.attendance import get_user_display_name

log = logging.getLogger("tempest.leave")


class LeaveService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Permission helpers ───────────────────────────────────────────────────

    async def _get_teacher_class_access(
        self, teacher_id: str, class_id: str
    ) -> Tuple[ClassGroup, bool, Optional[SharePermission]]:
        """
        Check if teacher is owner or an active shared collaborator with decision permission.
        """
        stmt = (
            select(ClassGroup)
            .where(ClassGroup.id == class_id)
            .options(
                joinedload(ClassGroup.owner).joinedload(TeacherProfile.user),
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
            detail="You do not have permission to manage leave requests for this class.",
        )

    def _ensure_can_decide_leave(
        self, is_owner: bool, permission: Optional[SharePermission]
    ) -> None:
        if is_owner:
            return
        if permission in (SharePermission.manage_roster, SharePermission.full_access):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your sharing permission does not permit deciding leave requests.",
        )

    # ── Student Leave Submission ─────────────────────────────────────────────

    async def submit_leave_request(
        self, student: StudentProfile, user: User, req: CreateLeaveRequest
    ) -> LeaveRequestResponse:
        """
        Submit a new leave request.
        Validates:
        - Date range: end_date >= start_date
        - Active membership in the specified class
        - No active overlapping leave requests for the same student and class
        Calculates authoritative UTC ISO timestamps:
        - teacher_response_deadline = now + 10h
        - review_window_ends_at = teacher_response_deadline + 2h (12h total)
        - expires_at = now + 24h
        """
        if req.end_date < req.start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="end_date cannot be earlier than start_date.",
            )

        # 1. Active membership verification
        stmt_mem = (
            select(ClassMembership)
            .where(
                ClassMembership.class_group_id == req.class_group_id,
                ClassMembership.student_id == student.id,
                ClassMembership.status == MembershipStatus.active,
            )
            .options(joinedload(ClassMembership.class_group).joinedload(ClassGroup.owner).joinedload(TeacherProfile.user))
        )
        membership = (await self.db.execute(stmt_mem)).scalar_one_or_none()
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only request leave for classes where you have an active membership.",
            )

        cg = membership.class_group

        # 2. Check for overlapping non-finalised leave requests
        active_statuses = [
            LeaveStatus.pending.value,
            LeaveStatus.approved.value,
            LeaveStatus.auto_rejected_review.value,
        ]
        stmt_overlap = (
            select(LeaveRequest)
            .where(
                LeaveRequest.student_id == student.id,
                LeaveRequest.class_group_id == req.class_group_id,
                LeaveRequest.status.in_(active_statuses),
                LeaveRequest.start_date <= req.end_date,
                LeaveRequest.end_date >= req.start_date,
            )
        )
        overlap = (await self.db.execute(stmt_overlap)).scalar_one_or_none()
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"You already have an active or approved leave request ({overlap.status}) "
                    f"overlapping with {req.start_date} to {req.end_date}."
                ),
            )

        # 3. Calculate authoritative deadlines
        now = datetime.now(timezone.utc)
        teacher_deadline = now + timedelta(hours=10)
        review_window = teacher_deadline + timedelta(hours=2)
        lifecycle_expiry = now + timedelta(hours=24)

        leave = LeaveRequest(
            student_id=student.id,
            class_group_id=req.class_group_id,
            attendance_session_id=req.attendance_session_id,
            start_date=req.start_date,
            end_date=req.end_date,
            leave_date=req.start_date,
            reason=req.reason.strip(),
            status=LeaveStatus.pending,
            teacher_response_deadline=teacher_deadline.isoformat(),
            review_window_ends_at=review_window.isoformat(),
            expires_at=lifecycle_expiry.isoformat(),
        )
        self.db.add(leave)
        await self.db.flush()

        # 4. Audit trail entry
        audit = LeaveAuditEntry(
            leave_request_id=leave.id,
            actor_id=user.id,
            from_status=None,
            to_status=LeaveStatus.pending.value,
            note="Leave request submitted by student.",
        )
        self.db.add(audit)

        # 5. Notify class owner
        if cg.owner and cg.owner.user_id:
            notif = Notification(
                recipient_id=cg.owner.user_id,
                category=NotificationCategory.leave,
                title=f"New Leave Request: {student.full_name}",
                body=(
                    f"Student {student.full_name} ({student.public_id}) submitted a leave request "
                    f"for {cg.name} from {req.start_date} to {req.end_date}. "
                    "You have 10 hours to respond before the 2-hour review window begins."
                ),
                action_reference=f"leave_request:{leave.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(leave)

        return self._format_leave_response(leave, cg, student, [audit])

    # ── Student Leave Cancellation ───────────────────────────────────────────

    async def cancel_leave_request(
        self, student: StudentProfile, user: User, leave_id: str
    ) -> LeaveRequestResponse:
        """
        Cancel a pending leave request before its decision deadline.
        """
        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.id == leave_id)
            .options(
                joinedload(LeaveRequest.class_group).joinedload(ClassGroup.owner),
                joinedload(LeaveRequest.student),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor),
            )
        )
        res = await self.db.execute(stmt)
        leave = res.scalar_one_or_none()
        if not leave:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Leave request not found.",
            )

        if leave.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only cancel your own leave requests.",
            )

        st_val = leave.status.value if hasattr(leave.status, "value") else str(leave.status)
        if st_val != "pending":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave request cannot be cancelled because it is currently '{st_val}'.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        if now_iso > leave.teacher_response_deadline:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Leave request cannot be cancelled after the teacher decision deadline.",
            )

        leave.status = LeaveStatus.cancelled
        audit = LeaveAuditEntry(
            leave_request_id=leave.id,
            actor_id=user.id,
            from_status="pending",
            to_status="cancelled",
            note="Leave request cancelled by student before decision deadline.",
        )
        self.db.add(audit)

        # Notify teacher
        cg = leave.class_group
        if cg and cg.owner and cg.owner.user_id:
            notif = Notification(
                recipient_id=cg.owner.user_id,
                category=NotificationCategory.leave,
                title=f"Leave Request Cancelled: {student.full_name}",
                body=(
                    f"Student {student.full_name} cancelled their leave request for "
                    f"{cg.name} ({leave.start_date} to {leave.end_date})."
                ),
                action_reference=f"leave_request:{leave.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(leave)

        return self._format_leave_response(leave, cg, student, leave.audit_entries + [audit])

    # ── Teacher Decision ─────────────────────────────────────────────────────

    async def decide_leave_request(
        self, teacher: TeacherProfile, user: User, leave_id: str, req: LeaveDecisionRequest
    ) -> LeaveRequestResponse:
        """
        Approve or reject a leave request.
        Rules:
        - Only authorised teachers can decide
        - Cannot decide if permanently rejected, expired, or cancelled
        - Cannot approve after finalisation deadline (expires_at or review_window_ends_at)
        - Can approve during the 2-hour review window (auto_rejected_review) before it closes
        - Stores actor, timestamp, and mandatory rejection reason
        - Preserves immutable decision history
        """
        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.id == leave_id)
            .options(
                joinedload(LeaveRequest.class_group),
                joinedload(LeaveRequest.student).joinedload(StudentProfile.user),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor),
            )
        )
        res = await self.db.execute(stmt)
        leave = res.scalar_one_or_none()
        if not leave:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Leave request not found.",
            )

        cg, is_owner, perm = await self._get_teacher_class_access(teacher.id, leave.class_group_id)
        self._ensure_can_decide_leave(is_owner, perm)

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        current_status = leave.status.value if hasattr(leave.status, "value") else str(leave.status)

        # 1. Closed state validation
        if current_status in ("rejected", "expired", "cancelled"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot decide a leave request that is permanently finalised as '{current_status}'.",
            )

        # 2. 24-hour maximum lifecycle validation
        if now_iso > leave.expires_at:
            leave.status = LeaveStatus.expired
            await self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The 24-hour maximum lifecycle for this leave request has elapsed. Request is expired.",
            )

        # 3. Review window validation
        if current_status == "auto_rejected_review":
            if leave.review_window_ends_at and now_iso > leave.review_window_ends_at:
                leave.status = LeaveStatus.rejected
                await self.db.commit()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The 2-hour review window has elapsed. The request is permanently rejected.",
                )
            # Within review window: approval is permitted!
            if req.decision == "rejected":
                # Confirming rejection
                pass

        elif current_status == "pending":
            if now_iso > leave.teacher_response_deadline:
                # 10 hours elapsed; if review window is still open, teacher can approve
                if leave.review_window_ends_at and now_iso <= leave.review_window_ends_at:
                    leave.status = LeaveStatus.auto_rejected_review
                else:
                    leave.status = LeaveStatus.rejected
                    await self.db.commit()
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="The teacher decision deadline and review window have passed.",
                    )

        # 4. Apply decision
        new_status = LeaveStatus.approved if req.decision == "approved" else LeaveStatus.rejected
        leave.status = new_status
        leave.decided_by_id = teacher.id
        leave.decided_at = now_iso
        leave.decision_reason = req.reason

        audit = LeaveAuditEntry(
            leave_request_id=leave.id,
            actor_id=user.id,
            from_status=current_status,
            to_status=new_status.value,
            note=req.reason or f"Leave request {new_status.value} by teacher.",
        )
        self.db.add(audit)

        # 5. Notify student
        if leave.student and leave.student.user_id:
            notif = Notification(
                recipient_id=leave.student.user_id,
                category=NotificationCategory.leave,
                title=f"Leave Request {req.decision.capitalize()}: {cg.name}",
                body=(
                    f"Your leave request for {leave.start_date} to {leave.end_date} was "
                    f"{req.decision} by {teacher.full_name}. "
                    f"Reason: {req.reason or 'No additional note.'}"
                ),
                action_reference=f"leave_request:{leave.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(leave)

        return self._format_leave_response(leave, cg, leave.student, leave.audit_entries + [audit])

    # ── Idempotent Lifecycle Sweep Job ───────────────────────────────────────

    async def sweep_deadlines(
        self, as_of_time: Optional[datetime] = None
    ) -> dict:
        """
        Idempotent background job that reconciles:
        1. 10-hour teacher response deadline -> transitions pending to auto_rejected_review
           (or rejected if review window also elapsed).
        2. 2-hour review window -> transitions auto_rejected_review to permanently rejected.
        3. 24-hour maximum lifecycle -> transitions any remaining active request to expired.
        Safe to run repeatedly; uses persisted ISO timestamps.
        """
        now = as_of_time or datetime.now(timezone.utc)
        now_iso = now.isoformat()

        stats = {
            "to_auto_rejected_review": 0,
            "to_rejected": 0,
            "to_expired": 0,
            "processed_at": now_iso,
        }

        # 1. Sweep pending requests past teacher_response_deadline
        stmt_pending = (
            select(LeaveRequest)
            .where(
                LeaveRequest.status == LeaveStatus.pending,
                LeaveRequest.teacher_response_deadline <= now_iso,
            )
            .options(
                joinedload(LeaveRequest.class_group).joinedload(ClassGroup.owner),
                joinedload(LeaveRequest.student),
            )
        )
        pending_expired = (await self.db.execute(stmt_pending)).scalars().all()

        for req in pending_expired:
            if req.review_window_ends_at and now_iso <= req.review_window_ends_at:
                # Transition to auto_rejected_review
                req.status = LeaveStatus.auto_rejected_review
                audit = LeaveAuditEntry(
                    leave_request_id=req.id,
                    from_status="pending",
                    to_status="auto_rejected_review",
                    note="10-hour teacher response deadline elapsed without action. 2-hour review window opened.",
                )
                self.db.add(audit)
                stats["to_auto_rejected_review"] += 1

                # Notify both parties
                cg_name = req.class_group.name if req.class_group else "Class"
                if req.student and req.student.user_id:
                    self.db.add(
                        Notification(
                            recipient_id=req.student.user_id,
                            category=NotificationCategory.leave,
                            title=f"Leave Request Awaiting Review: {cg_name}",
                            body=(
                                f"Approval was not received within 10 hours for your leave request ({req.start_date} to {req.end_date}). "
                                "A 2-hour review window is now active."
                            ),
                            action_reference=f"leave_request:{req.id}",
                        )
                    )
                if req.class_group and req.class_group.owner and req.class_group.owner.user_id:
                    self.db.add(
                        Notification(
                            recipient_id=req.class_group.owner.user_id,
                            category=NotificationCategory.leave,
                            title=f"Leave Request Review Window Open: {cg_name}",
                            body=(
                                f"10 hours elapsed without response for student {req.student.full_name if req.student else 'Unknown'}. "
                                "You have a 2-hour review window to approve this request before it permanently rejects."
                            ),
                            action_reference=f"leave_request:{req.id}",
                        )
                    )
            else:
                # Review window also elapsed: finalise as rejected
                req.status = LeaveStatus.rejected
                audit = LeaveAuditEntry(
                    leave_request_id=req.id,
                    from_status="pending",
                    to_status="rejected",
                    note="Teacher response deadline and review window elapsed without response. Auto-rejected.",
                )
                self.db.add(audit)
                stats["to_rejected"] += 1

        # 2. Sweep auto_rejected_review requests past review_window_ends_at
        stmt_review = (
            select(LeaveRequest)
            .where(
                LeaveRequest.status == LeaveStatus.auto_rejected_review,
                LeaveRequest.review_window_ends_at <= now_iso,
            )
            .options(
                joinedload(LeaveRequest.class_group).joinedload(ClassGroup.owner),
                joinedload(LeaveRequest.student),
            )
        )
        review_expired = (await self.db.execute(stmt_review)).scalars().all()

        for req in review_expired:
            req.status = LeaveStatus.rejected
            audit = LeaveAuditEntry(
                leave_request_id=req.id,
                from_status="auto_rejected_review",
                to_status="rejected",
                note="2-hour review window elapsed without teacher approval. Permanently rejected.",
            )
            self.db.add(audit)
            stats["to_rejected"] += 1

            if req.student and req.student.user_id:
                self.db.add(
                    Notification(
                        recipient_id=req.student.user_id,
                        category=NotificationCategory.leave,
                        title="Leave Request Finalised: Rejected",
                        body=f"Your leave request for {req.start_date} to {req.end_date} was permanently rejected as the review window closed.",
                        action_reference=f"leave_request:{req.id}",
                    )
                )

        # 3. Sweep any request past 24-hour maximum lifecycle
        active_undecided = [LeaveStatus.pending.value, LeaveStatus.auto_rejected_review.value]
        stmt_max = (
            select(LeaveRequest)
            .where(
                LeaveRequest.status.in_(active_undecided),
                LeaveRequest.expires_at <= now_iso,
            )
        )
        max_expired = (await self.db.execute(stmt_max)).scalars().all()

        for req in max_expired:
            old_st = req.status.value if hasattr(req.status, "value") else str(req.status)
            req.status = LeaveStatus.expired
            audit = LeaveAuditEntry(
                leave_request_id=req.id,
                from_status=old_st,
                to_status="expired",
                note="24-hour maximum request lifecycle elapsed. Expired.",
            )
            self.db.add(audit)
            stats["to_expired"] += 1

        await self.db.commit()
        return stats

    # ── Post-Leave Checks & Absence Alerts ───────────────────────────────────

    async def check_post_leave_attendance(self, leave_id: str) -> PostLeaveCheckResult:
        """
        Check attendance after the leave period has completed.
        - Verifies conducted sessions during the requested period.
        - Checks if the student was marked absent for conducted classes *after* the leave end date.
        - If absent after leave end date, triggers notifications to student and teacher.
        - Does NOT automatically change attendance to present merely because leave was approved.
        """
        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.id == leave_id)
            .options(
                joinedload(LeaveRequest.class_group).joinedload(ClassGroup.owner),
                joinedload(LeaveRequest.student),
            )
        )
        res = await self.db.execute(stmt)
        leave = res.scalar_one_or_none()
        if not leave:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Leave request not found.",
            )

        st_val = leave.status.value if hasattr(leave.status, "value") else str(leave.status)
        if st_val != "approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Post-leave attendance check is only applicable to approved leave requests.",
            )

        # 1. Check missed conducted sessions during leave period
        stmt_during = (
            select(AttendanceRecord)
            .join(AttendanceRecord.session)
            .where(
                AttendanceRecord.student_id == leave.student_id,
                AttendanceSession.class_group_id == leave.class_group_id,
                AttendanceSession.session_date >= leave.start_date,
                AttendanceSession.session_date <= leave.end_date,
            )
        )
        records_during = (await self.db.execute(stmt_during)).scalars().all()

        # 2. Check attendance for classes after leave end date
        stmt_after = (
            select(AttendanceRecord)
            .join(AttendanceRecord.session)
            .where(
                AttendanceRecord.student_id == leave.student_id,
                AttendanceSession.class_group_id == leave.class_group_id,
                AttendanceSession.session_date > leave.end_date,
            )
            .options(joinedload(AttendanceRecord.session))
            .order_by(AttendanceSession.session_date.asc())
        )
        records_after = (await self.db.execute(stmt_after)).scalars().all()

        unexcused_after = [
            r for r in records_after
            if (r.state.value if hasattr(r.state, "value") else str(r.state)) == "absent"
        ]

        alert_triggered = False
        message = "Post-leave check complete. No post-leave absence alert needed."

        if unexcused_after:
            alert_triggered = True
            latest_absent_date = unexcused_after[0].session.session_date
            message = (
                f"Student was marked absent on {latest_absent_date} after returning from "
                f"approved leave ({leave.start_date} to {leave.end_date}). Alerts delivered."
            )

            # Notify student
            if leave.student and leave.student.user_id:
                self.db.add(
                    Notification(
                        recipient_id=leave.student.user_id,
                        category=NotificationCategory.attendance,
                        title="Post-Leave Absence Alert",
                        body=(
                            f"You were marked absent on {latest_absent_date} following your approved "
                            f"leave period ({leave.start_date} to {leave.end_date}). Please check with your teacher."
                        ),
                        action_reference=f"attendance_record:{unexcused_after[0].id}",
                    )
                )

            # Notify teacher
            cg = leave.class_group
            if cg and cg.owner and cg.owner.user_id:
                self.db.add(
                    Notification(
                        recipient_id=cg.owner.user_id,
                        category=NotificationCategory.attendance,
                        title=f"Post-Leave Absence Alert: {leave.student.full_name}",
                        body=(
                            f"Student {leave.student.full_name} ({leave.student.public_id}) was marked absent on "
                            f"{latest_absent_date} after their approved leave ({leave.start_date} to {leave.end_date})."
                        ),
                        action_reference=f"leave_request:{leave.id}",
                    )
                )

            await self.db.commit()

        return PostLeaveCheckResult(
            leave_id=leave.id,
            student_id=leave.student_id,
            student_name=leave.student.full_name if leave.student else "Student",
            class_name=leave.class_group.name if leave.class_group else "Class",
            missed_conducted_sessions=len(records_during),
            unexcused_absences_count=len(unexcused_after),
            alert_triggered=alert_triggered,
            message=message,
        )

    # ── Board & Query Views ──────────────────────────────────────────────────

    async def get_student_leaves(
        self, student_id: str, status_filter: Optional[str] = None
    ) -> List[LeaveRequestResponse]:
        """
        List all leave requests for a student with optional status filtering.
        """
        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.student_id == student_id)
            .options(
                joinedload(LeaveRequest.class_group),
                joinedload(LeaveRequest.student),
                joinedload(LeaveRequest.decided_by),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor).selectinload(User.teacher_profile),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor).selectinload(User.student_profile),
            )
            .order_by(LeaveRequest.created_at.desc())
        )

        if status_filter and status_filter.lower() != "all":
            stmt = stmt.where(LeaveRequest.status == status_filter.lower())

        leaves = (await self.db.execute(stmt)).scalars().all()
        return [
            self._format_leave_response(l, l.class_group, l.student, l.audit_entries)
            for l in leaves
        ]

    async def get_teacher_leave_board(
        self,
        teacher: TeacherProfile,
        status_filter: Optional[str] = None,
        class_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[LeaveRequestResponse]:
        """
        List leave requests across classes owned or shared with the teacher.
        Supports filtering by status (pending, awaiting_review, approved, rejected, all)
        and date ranges.
        """
        # 1. Authorised class IDs
        stmt_owned = select(ClassGroup.id).where(ClassGroup.owner_id == teacher.id)
        owned_ids = set((await self.db.execute(stmt_owned)).scalars().all())

        stmt_shared = (
            select(ClassShare.class_group_id)
            .where(
                ClassShare.shared_with_id == teacher.id,
                ClassShare.status == ShareStatus.accepted,
                ClassShare.permission.in_([SharePermission.manage_roster, SharePermission.full_access]),
            )
        )
        shared_ids = set((await self.db.execute(stmt_shared)).scalars().all())
        all_class_ids = list(owned_ids.union(shared_ids))

        if not all_class_ids:
            return []

        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.class_group_id.in_(all_class_ids))
            .options(
                joinedload(LeaveRequest.class_group),
                joinedload(LeaveRequest.student),
                joinedload(LeaveRequest.decided_by),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor).selectinload(User.teacher_profile),
                selectinload(LeaveRequest.audit_entries).selectinload(LeaveAuditEntry.actor).selectinload(User.student_profile),
            )
            .order_by(LeaveRequest.created_at.desc())
        )

        if class_id:
            if class_id not in all_class_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to leave requests for this class.",
                )
            stmt = stmt.where(LeaveRequest.class_group_id == class_id)

        if status_filter and status_filter.lower() != "all":
            sf = status_filter.lower()
            if sf == "awaiting_review":
                stmt = stmt.where(LeaveRequest.status == LeaveStatus.auto_rejected_review)
            else:
                stmt = stmt.where(LeaveRequest.status == sf)

        if start_date:
            stmt = stmt.where(LeaveRequest.start_date >= start_date)
        if end_date:
            stmt = stmt.where(LeaveRequest.end_date <= end_date)

        leaves = (await self.db.execute(stmt)).scalars().all()
        return [
            self._format_leave_response(l, l.class_group, l.student, l.audit_entries)
            for l in leaves
        ]

    # ── Formatting Helper ────────────────────────────────────────────────────

    def _format_leave_response(
        self,
        leave: LeaveRequest,
        class_group: Optional[ClassGroup],
        student: Optional[StudentProfile],
        audit_entries: List[LeaveAuditEntry],
    ) -> LeaveRequestResponse:
        now_utc = datetime.now(timezone.utc).isoformat()
        audits = sorted(audit_entries, key=lambda a: a.created_at or datetime.min.replace(tzinfo=timezone.utc))

        audit_responses = [
            LeaveAuditEntryResponse(
                id=a.id,
                actor_id=a.actor_id,
                actor_name=get_user_display_name(a.actor) if hasattr(a, "actor") and a.actor else "System",
                from_status=a.from_status,
                to_status=a.to_status,
                note=a.note,
                created_at=a.created_at.isoformat() if a.created_at else "",
            )
            for a in audits
        ]

        decided_by_name = None
        if leave.decided_by:
            decided_by_name = leave.decided_by.full_name

        st_val = leave.status.value if hasattr(leave.status, "value") else str(leave.status)

        return LeaveRequestResponse(
            id=leave.id,
            student_id=leave.student_id,
            student_name=student.full_name if student else "",
            student_public_id=student.public_id if student else "",
            class_group_id=leave.class_group_id,
            class_name=class_group.name if class_group else "",
            subject=class_group.subject if class_group else "",
            start_date=leave.start_date,
            end_date=leave.end_date,
            reason=leave.reason,
            status=st_val,
            decided_by_id=leave.decided_by_id,
            decided_by_name=decided_by_name,
            decided_at=leave.decided_at,
            decision_reason=leave.decision_reason,
            teacher_response_deadline=leave.teacher_response_deadline,
            review_window_ends_at=leave.review_window_ends_at,
            expires_at=leave.expires_at,
            created_at=leave.created_at.isoformat() if leave.created_at else now_utc,
            audit_history=audit_responses,
        )

