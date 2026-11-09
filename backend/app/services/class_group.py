"""
app/services/class_group.py
───────────────────────────
Service layer for class group management, invitations, rosters, roll numbers,
and teacher-to-teacher sharing.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.class_group import ClassGroup, ClassMembership, ClassMessage, ClassShare, Invitation
from app.models.communication import Notification
from app.models.enums import (
    InvitationStatus,
    MembershipStatus,
    NotificationCategory,
    SharePermission,
    ShareStatus,
    UserRole,
)
from app.models.user import StudentProfile, TeacherProfile, User
from app.schemas.class_group import (
    ClassMessageResponse,
    ClassResponse,
    CreateClassMessageRequest,
    CreateClassRequest,
    InviteStudentRequest,
    PaginatedRosterResponse,
    RosterMemberItem,
    ShareClassRequest,
    ShareClassResponse,
    StudentClassItem,
    UpdateClassRequest,
)

log = logging.getLogger("tempest.class_group")


class ClassGroupService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Permission helpers ───────────────────────────────────────────────────

    async def _get_teacher_class_access(
        self, teacher_id: str, class_id: str
    ) -> Tuple[ClassGroup, bool, Optional[SharePermission]]:
        """
        Check if teacher is owner or an active shared collaborator.
        Returns: (ClassGroup, is_owner, permission)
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
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class group not found.")

        if cg.owner_id == teacher_id:
            return cg, True, SharePermission.full_access

        for share in cg.shared_access:
            if share.shared_with_id == teacher_id and share.status == ShareStatus.accepted:
                return cg, False, share.permission

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this class group.",
        )

    # ── Class Group CRUD ─────────────────────────────────────────────────────

    async def create_class(self, teacher: TeacherProfile, req: CreateClassRequest) -> ClassGroup:
        cg = ClassGroup(
            owner_id=teacher.id,
            name=req.name.strip(),
            subject=req.subject.strip(),
            description=req.description,
            academic_year=req.academic_year,
            section=req.section,
            is_active=True,
        )
        self.db.add(cg)
        await self.db.commit()
        await self.db.refresh(cg)
        log.info(f"Class group created: id={cg.id} name='{cg.name}' owner_id={teacher.id}")
        return cg

    async def update_class(
        self, teacher: TeacherProfile, class_id: str, req: UpdateClassRequest
    ) -> ClassGroup:
        cg, is_owner, perm = await self._get_teacher_class_access(teacher.id, class_id)
        if not is_owner and perm != SharePermission.full_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the class owner or teachers with full access can update class details.",
            )

        if req.name is not None:
            cg.name = req.name.strip()
        if req.subject is not None:
            cg.subject = req.subject.strip()
        if req.description is not None:
            cg.description = req.description
        if req.academic_year is not None:
            cg.academic_year = req.academic_year
        if req.section is not None:
            cg.section = req.section
        if req.is_active is not None:
            cg.is_active = req.is_active

        await self.db.commit()
        await self.db.refresh(cg)
        return cg

    async def list_teacher_classes(self, teacher: TeacherProfile) -> List[ClassResponse]:
        # Owned classes
        owned_stmt = (
            select(ClassGroup)
            .where(ClassGroup.owner_id == teacher.id)
            .options(
                joinedload(ClassGroup.owner),
                selectinload(ClassGroup.memberships),
            )
        )
        owned_res = await self.db.execute(owned_stmt)
        owned_classes = owned_res.scalars().all()

        # Shared classes (accepted only)
        shared_stmt = (
            select(ClassShare)
            .where(
                ClassShare.shared_with_id == teacher.id,
                ClassShare.status == ShareStatus.accepted,
            )
            .options(
                joinedload(ClassShare.class_group).joinedload(ClassGroup.owner),
                joinedload(ClassShare.class_group).selectinload(ClassGroup.memberships),
            )
        )
        shared_res = await self.db.execute(shared_stmt)
        shares = shared_res.scalars().all()

        result: List[ClassResponse] = []
        for c in owned_classes:
            active_students = sum(1 for m in c.memberships if m.status == MembershipStatus.active)
            result.append(
                ClassResponse(
                    id=c.id,
                    owner_id=c.owner_id,
                    owner_name=c.owner.full_name,
                    name=c.name,
                    subject=c.subject,
                    description=c.description,
                    academic_year=c.academic_year,
                    section=c.section,
                    is_active=c.is_active,
                    is_owner=True,
                    my_permission="full_access",
                    student_count=active_students,
                )
            )

        for s in shares:
            c = s.class_group
            active_students = sum(1 for m in c.memberships if m.status == MembershipStatus.active)
            perm_val = s.permission.value if hasattr(s.permission, "value") else str(s.permission)
            result.append(
                ClassResponse(
                    id=c.id,
                    owner_id=c.owner_id,
                    owner_name=c.owner.full_name,
                    name=c.name,
                    subject=s.subject_offering or c.subject,
                    description=c.description,
                    academic_year=c.academic_year,
                    section=c.section,
                    is_active=c.is_active,
                    is_owner=False,
                    my_permission=perm_val,
                    student_count=active_students,
                )
            )

        return result

    # ── Invitations Workflow ─────────────────────────────────────────────────

    async def invite_student(
        self, teacher: TeacherProfile, class_id: str, req: InviteStudentRequest
    ) -> Tuple[Invitation, ClassGroup]:
        cg, is_owner, perm = await self._get_teacher_class_access(teacher.id, class_id)
        if not is_owner and perm not in (SharePermission.manage_roster, SharePermission.full_access):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to invite students to this class.",
            )

        ident = req.identifier.strip()
        # Find student by Public ID or email
        student_stmt = (
            select(StudentProfile)
            .join(User, StudentProfile.user_id == User.id)
            .where(
                or_(
                    StudentProfile.public_id == ident.upper(),
                    User.email == ident.lower(),
                )
            )
            .options(joinedload(StudentProfile.user))
        )
        s_res = await self.db.execute(student_stmt)
        student = s_res.scalar_one_or_none()

        target_email = student.user.email if student else ident.lower()
        target_student_id = student.id if student else None

        # Check if already an active member
        if student:
            mem_stmt = select(ClassMembership).where(
                ClassMembership.class_group_id == class_id,
                ClassMembership.student_id == student.id,
                ClassMembership.status == MembershipStatus.active,
            )
            existing_mem = await self.db.execute(mem_stmt)
            if existing_mem.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Student is already an active member of this class.",
                )

        # Check existing pending invitation
        inv_stmt = select(Invitation).where(
            Invitation.class_group_id == class_id,
            Invitation.invitee_email == target_email,
            Invitation.status == InvitationStatus.pending,
        )
        existing_inv = await self.db.execute(inv_stmt)
        if existing_inv.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A pending invitation has already been sent to this student.",
            )

        expires = datetime.now(timezone.utc) + timedelta(days=7)
        invitation = Invitation(
            class_group_id=class_id,
            invited_by_id=teacher.id,
            invitee_email=target_email,
            student_id=target_student_id,
            status=InvitationStatus.pending,
            expires_at=expires.isoformat(),
        )
        self.db.add(invitation)

        # In-app notification to the student if registered
        if student:
            notif = Notification(
                recipient_id=student.user.id,
                category=NotificationCategory.class_invite,
                title=f"Class Invitation: {cg.name}",
                body=f"Teacher {teacher.full_name} invited you to join '{cg.name}' ({cg.subject}).",
                action_reference=f"class_invitation:{invitation.id}",
            )
            self.db.add(notif)

        await self.db.commit()
        await self.db.refresh(invitation)
        return invitation, cg

    async def list_student_invitations(self, student: StudentProfile) -> List[Invitation]:
        user_email = student.user.email
        stmt = (
            select(Invitation)
            .where(
                or_(
                    Invitation.student_id == student.id,
                    Invitation.invitee_email == user_email,
                ),
                Invitation.status == InvitationStatus.pending,
            )
            .options(
                joinedload(Invitation.class_group).joinedload(ClassGroup.owner),
                joinedload(Invitation.invited_by),
            )
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def respond_to_invitation(
        self, student: StudentProfile, invitation_id: str, accept: bool
    ) -> ClassMembership | None:
        stmt = (
            select(Invitation)
            .where(Invitation.id == invitation_id)
            .options(joinedload(Invitation.class_group))
        )
        res = await self.db.execute(stmt)
        invitation = res.scalar_one_or_none()

        if not invitation:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

        # Ensure invitation belongs to this student
        if invitation.invitee_email.lower() != student.user.email.lower() and invitation.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot respond to an invitation addressed to another account.",
            )

        if invitation.status != InvitationStatus.pending:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invitation has already been {invitation.status.value}.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        invitation.responded_at = now_iso

        if not accept:
            invitation.status = InvitationStatus.declined
            await self.db.commit()
            return None

        # Accept invitation: transactionally assign roll number
        invitation.status = InvitationStatus.accepted
        invitation.student_id = student.id

        # Re-check membership
        mem_check = select(ClassMembership).where(
            ClassMembership.class_group_id == invitation.class_group_id,
            ClassMembership.student_id == student.id,
        )
        existing_mem_res = await self.db.execute(mem_check)
        existing_mem = existing_mem_res.scalar_one_or_none()

        if existing_mem:
            existing_mem.status = MembershipStatus.active
            existing_mem.is_active = True
            existing_mem.left_at = None
            membership = existing_mem
        else:
            # Concurrency-safe roll number assignment: max(roll_number) + 1
            max_roll_stmt = select(func.coalesce(func.max(ClassMembership.roll_number), 0)).where(
                ClassMembership.class_group_id == invitation.class_group_id
            )
            max_roll_res = await self.db.execute(max_roll_stmt)
            next_roll = max_roll_res.scalar_one() + 1

            membership = ClassMembership(
                class_group_id=invitation.class_group_id,
                student_id=student.id,
                roll_number=next_roll,
                status=MembershipStatus.active,
                is_active=True,
            )
            self.db.add(membership)

        await self.db.commit()
        await self.db.refresh(membership)
        log.info(f"Student {student.public_id} joined class {invitation.class_group_id} with roll={membership.roll_number}")
        return membership

    # ── Roster & Membership ──────────────────────────────────────────────────

    async def get_class_roster(
        self,
        teacher: TeacherProfile,
        class_id: str,
        query: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedRosterResponse:
        cg, _, _ = await self._get_teacher_class_access(teacher.id, class_id)

        base_stmt = (
            select(ClassMembership)
            .join(StudentProfile, ClassMembership.student_id == StudentProfile.id)
            .join(User, StudentProfile.user_id == User.id)
            .where(
                ClassMembership.class_group_id == class_id,
                ClassMembership.status == MembershipStatus.active,
            )
            .options(
                joinedload(ClassMembership.student).joinedload(StudentProfile.user)
            )
        )

        if query:
            q = f"%{query.strip()}%"
            base_stmt = base_stmt.where(
                or_(
                    StudentProfile.full_name.ilike(q),
                    StudentProfile.public_id.ilike(q),
                    User.email.ilike(q),
                )
            )

        # Count total
        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = (await self.db.execute(count_stmt)).scalar_one()

        # Stable order: roll_number asc, then full_name asc
        paginated_stmt = (
            base_stmt.order_by(ClassMembership.roll_number.asc(), StudentProfile.full_name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        res = await self.db.execute(paginated_stmt)
        memberships = res.scalars().all()

        items = [
            RosterMemberItem(
                membership_id=m.id,
                student_id=m.student_id,
                student_public_id=m.student.public_id,
                student_name=m.student.full_name,
                student_email=m.student.user.email,
                roll_number=m.roll_number,
                status=m.status,
                joined_at=m.created_at.isoformat() if hasattr(m.created_at, "isoformat") else str(m.created_at),
                left_at=m.left_at,
            )
            for m in memberships
        ]

        return PaginatedRosterResponse(
            class_id=cg.id,
            class_name=cg.name,
            total_members=total,
            page=page,
            page_size=page_size,
            items=items,
        )

    async def remove_student_from_class(
        self, teacher: TeacherProfile, class_id: str, student_id: str
    ) -> None:
        cg, is_owner, perm = await self._get_teacher_class_access(teacher.id, class_id)
        if not is_owner and perm not in (SharePermission.manage_roster, SharePermission.full_access):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to remove students from this class.",
            )

        stmt = select(ClassMembership).where(
            ClassMembership.class_group_id == class_id,
            ClassMembership.student_id == student_id,
            ClassMembership.status == MembershipStatus.active,
        )
        res = await self.db.execute(stmt)
        mem = res.scalar_one_or_none()
        if not mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active membership not found.")

        # Soft removal: preserve roll number and history
        mem.status = MembershipStatus.removed
        mem.is_active = False
        mem.left_at = datetime.now(timezone.utc).isoformat()
        await self.db.commit()
        log.info(f"Student {student_id} removed from class {class_id} by teacher {teacher.id}")

    async def student_leave_class(self, student: StudentProfile, class_id: str) -> None:
        stmt = select(ClassMembership).where(
            ClassMembership.class_group_id == class_id,
            ClassMembership.student_id == student.id,
            ClassMembership.status == MembershipStatus.active,
        )
        res = await self.db.execute(stmt)
        mem = res.scalar_one_or_none()
        if not mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active membership not found.")

        mem.status = MembershipStatus.left
        mem.is_active = False
        mem.left_at = datetime.now(timezone.utc).isoformat()
        await self.db.commit()
        log.info(f"Student {student.public_id} voluntarily left class {class_id}")

    # ── Student Connected Views ──────────────────────────────────────────────

    async def list_student_classes(self, student: StudentProfile) -> List[StudentClassItem]:
        stmt = (
            select(ClassMembership)
            .join(ClassGroup, ClassMembership.class_group_id == ClassGroup.id)
            .join(TeacherProfile, ClassGroup.owner_id == TeacherProfile.id)
            .where(
                ClassMembership.student_id == student.id,
                ClassMembership.status == MembershipStatus.active,
            )
            .options(
                joinedload(ClassMembership.class_group).joinedload(ClassGroup.owner)
            )
        )
        res = await self.db.execute(stmt)
        memberships = res.scalars().all()

        return [
            StudentClassItem(
                class_id=m.class_group.id,
                name=m.class_group.name,
                subject=m.class_group.subject,
                section=m.class_group.section,
                teacher_name=m.class_group.owner.full_name,
                teacher_public_id=m.class_group.owner.public_id,
                roll_number=m.roll_number,
                membership_status=m.status,
                is_active=m.class_group.is_active,
            )
            for m in memberships
        ]

    # ── Teacher-to-Teacher Class Sharing ─────────────────────────────────────

    async def invite_teacher_share(
        self, owner: TeacherProfile, class_id: str, req: ShareClassRequest
    ) -> Tuple[ClassShare, ClassGroup, TeacherProfile]:
        stmt = select(ClassGroup).where(ClassGroup.id == class_id, ClassGroup.owner_id == owner.id)
        res = await self.db.execute(stmt)
        cg = res.scalar_one_or_none()
        if not cg:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the class owner can share this class with other teachers.",
            )

        ident = req.teacher_identifier.strip()
        t_stmt = (
            select(TeacherProfile)
            .join(User, TeacherProfile.user_id == User.id)
            .where(
                or_(
                    TeacherProfile.public_id == ident.upper(),
                    User.email == ident.lower(),
                )
            )
            .options(joinedload(TeacherProfile.user))
        )
        t_res = await self.db.execute(t_stmt)
        target_teacher = t_res.scalar_one_or_none()
        if not target_teacher:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target teacher not found.")

        if target_teacher.id == owner.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot share class with yourself.")

        # Check existing share
        s_stmt = select(ClassShare).where(
            ClassShare.class_group_id == class_id,
            ClassShare.shared_with_id == target_teacher.id,
        )
        existing = (await self.db.execute(s_stmt)).scalar_one_or_none()

        if existing:
            if existing.status in (ShareStatus.accepted, ShareStatus.pending):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Sharing relationship is already {existing.status.value}.",
                )
            # Re-invite
            existing.status = ShareStatus.pending
            existing.permission = req.permission
            existing.subject_offering = req.subject_offering
            existing.responded_at = None
            share = existing
        else:
            share = ClassShare(
                class_group_id=class_id,
                shared_with_id=target_teacher.id,
                permission=req.permission,
                status=ShareStatus.pending,
                subject_offering=req.subject_offering,
            )
            self.db.add(share)

        # Notify invited teacher
        notif = Notification(
            recipient_id=target_teacher.user.id,
            category=NotificationCategory.system,
            title=f"Class Share Invitation: {cg.name}",
            body=f"{owner.full_name} invited you to collaborate on '{cg.name}' with permission '{req.permission.value}'.",
            action_reference=f"class_share:{share.id}",
        )
        self.db.add(notif)
        await self.db.commit()
        await self.db.refresh(share)
        return share, cg, target_teacher

    async def list_pending_shares(self, teacher: TeacherProfile) -> List[ClassShare]:
        stmt = (
            select(ClassShare)
            .where(
                ClassShare.shared_with_id == teacher.id,
                ClassShare.status == ShareStatus.pending,
            )
            .options(
                joinedload(ClassShare.class_group).joinedload(ClassGroup.owner),
                joinedload(ClassShare.shared_with),
            )
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def respond_to_share(
        self, teacher: TeacherProfile, share_id: str, accept: bool
    ) -> ClassShare:
        stmt = select(ClassShare).where(ClassShare.id == share_id, ClassShare.shared_with_id == teacher.id)
        res = await self.db.execute(stmt)
        share = res.scalar_one_or_none()
        if not share:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share invitation not found.")

        if share.status != ShareStatus.pending:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Share request already {share.status.value}.")

        share.status = ShareStatus.accepted if accept else ShareStatus.declined
        share.responded_at = datetime.now(timezone.utc).isoformat()
        await self.db.commit()
        await self.db.refresh(share)
        return share

    async def revoke_share(self, owner: TeacherProfile, class_id: str, share_id: str) -> None:
        cg_stmt = select(ClassGroup).where(ClassGroup.id == class_id, ClassGroup.owner_id == owner.id)
        cg = (await self.db.execute(cg_stmt)).scalar_one_or_none()
        if not cg:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only class owner can revoke shares.")

        s_stmt = select(ClassShare).where(ClassShare.id == share_id, ClassShare.class_group_id == class_id)
        share = (await self.db.execute(s_stmt)).scalar_one_or_none()
        if not share:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share record not found.")

        share.status = ShareStatus.revoked
        await self.db.commit()
        log.info(f"Class share {share_id} revoked by owner {owner.id}")

    # ── Class Discussion / Chat ──────────────────────────────────────────────

    async def verify_class_participant(self, user: User, class_id: str) -> ClassGroup:
        """Verify that a user (student or teacher) has access to this class."""
        cg_res = await self.db.execute(select(ClassGroup).where(ClassGroup.id == class_id))
        cg = cg_res.scalar_one_or_none()
        if not cg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

        user_role = user.role.value if hasattr(user.role, "value") else str(user.role)
        if user_role == "teacher":
            t_profile = user.teacher_profile
            if not t_profile:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required.")
            if cg.owner_id == t_profile.id:
                return cg
            sh_stmt = select(ClassShare).where(
                ClassShare.class_group_id == class_id,
                ClassShare.shared_with_id == t_profile.id,
                ClassShare.status == ShareStatus.accepted,
            )
            sh_res = await self.db.execute(sh_stmt)
            if sh_res.scalar_one_or_none():
                return cg
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this class.")

        elif user_role == "student":
            s_profile = user.student_profile
            if not s_profile:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student profile required.")
            mem_stmt = select(ClassMembership).where(
                ClassMembership.class_group_id == class_id,
                ClassMembership.student_id == s_profile.id,
                ClassMembership.status == MembershipStatus.active,
            )
            mem_res = await self.db.execute(mem_stmt)
            if mem_res.scalar_one_or_none():
                return cg
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not enrolled in this class.")

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    async def get_class_messages(self, user: User, class_id: str, limit: int = 100) -> List[ClassMessage]:
        await self.verify_class_participant(user, class_id)
        stmt = (
            select(ClassMessage)
            .where(ClassMessage.class_group_id == class_id)
            .order_by(ClassMessage.created_at.asc())
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def create_class_message(
        self, user: User, class_id: str, req: CreateClassMessageRequest
    ) -> ClassMessage:
        await self.verify_class_participant(user, class_id)
        user_role = user.role.value if hasattr(user.role, "value") else str(user.role)
        if user_role == "teacher":
            sender_name = user.teacher_profile.full_name if user.teacher_profile else user.email
            sender_pub_id = user.teacher_profile.public_id if user.teacher_profile else "T000000"
        else:
            sender_name = user.student_profile.full_name if user.student_profile else user.email
            sender_pub_id = user.student_profile.public_id if user.student_profile else "S000000"

        msg = ClassMessage(
            class_group_id=class_id,
            sender_user_id=user.id,
            sender_name=sender_name,
            sender_role=user_role,
            sender_public_id=sender_pub_id,
            content=req.content.strip(),
        )
        self.db.add(msg)
        await self.db.commit()
        await self.db.refresh(msg)
        log.info(f"Class message posted in class={class_id} by user={user.id}")
        return msg
