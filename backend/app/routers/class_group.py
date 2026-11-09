"""
app/routers/class_group.py
──────────────────────────
Endpoints for class management, student invitations, roster queries, and teacher sharing.
"""
from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.class_group import (
    ClassMessageResponse,
    ClassResponse,
    CreateClassMessageRequest,
    CreateClassRequest,
    InvitationResponse,
    InviteStudentRequest,
    PaginatedRosterResponse,
    ShareClassRequest,
    ShareClassResponse,
    StudentClassItem,
    UpdateClassRequest,
)
from app.services.class_group import ClassGroupService

router = APIRouter(prefix="/classes", tags=["Classes, Rosters & Collaboration"])


# ── Teacher Class Management ─────────────────────────────────────────────────

@router.post("", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
async def create_class(
    req: CreateClassRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    cg = await service.create_class(user.teacher_profile, req)
    return ClassResponse(
        id=cg.id,
        owner_id=cg.owner_id,
        owner_name=user.teacher_profile.full_name,
        name=cg.name,
        subject=cg.subject,
        description=cg.description,
        academic_year=cg.academic_year,
        section=cg.section,
        is_active=cg.is_active,
        is_owner=True,
        my_permission="full_access",
        student_count=0,
    )


@router.get("", response_model=List[ClassResponse])
async def list_teacher_classes(
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    return await service.list_teacher_classes(user.teacher_profile)


@router.patch("/{class_id}", response_model=ClassResponse)
async def update_class(
    class_id: str,
    req: UpdateClassRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    cg = await service.update_class(user.teacher_profile, class_id, req)
    return ClassResponse(
        id=cg.id,
        owner_id=cg.owner_id,
        owner_name=user.teacher_profile.full_name,
        name=cg.name,
        subject=cg.subject,
        description=cg.description,
        academic_year=cg.academic_year,
        section=cg.section,
        is_active=cg.is_active,
        is_owner=cg.owner_id == user.teacher_profile.id,
        my_permission="full_access",
        student_count=0,
    )


# ── Student Invitations ──────────────────────────────────────────────────────

@router.post("/{class_id}/invitations", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def invite_student(
    class_id: str,
    req: InviteStudentRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    inv, cg = await service.invite_student(user.teacher_profile, class_id, req)
    return InvitationResponse(
        id=inv.id,
        class_group_id=inv.class_group_id,
        class_name=cg.name,
        subject=cg.subject,
        inviter_name=user.teacher_profile.full_name,
        invitee_email=inv.invitee_email,
        student_public_id=None,
        status=inv.status,
        created_at=inv.created_at.isoformat() if hasattr(inv.created_at, "isoformat") else str(inv.created_at),
        expires_at=inv.expires_at,
    )


@router.get("/invitations/me", response_model=List[InvitationResponse])
async def list_my_invitations(
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    invitations = await service.list_student_invitations(user.student_profile)
    return [
        InvitationResponse(
            id=inv.id,
            class_group_id=inv.class_group_id,
            class_name=inv.class_group.name,
            subject=inv.class_group.subject,
            inviter_name=inv.invited_by.full_name if inv.invited_by else "Teacher",
            invitee_email=inv.invitee_email,
            student_public_id=user.student_profile.public_id,
            status=inv.status,
            created_at=inv.created_at.isoformat() if hasattr(inv.created_at, "isoformat") else str(inv.created_at),
            expires_at=inv.expires_at,
        )
        for inv in invitations
    ]


@router.post("/invitations/{invitation_id}/accept", status_code=status.HTTP_200_OK)
async def accept_invitation(
    invitation_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    membership = await service.respond_to_invitation(user.student_profile, invitation_id, accept=True)
    return {
        "message": "Class invitation accepted successfully.",
        "class_id": membership.class_group_id if membership else None,
        "roll_number": membership.roll_number if membership else None,
    }


@router.post("/invitations/{invitation_id}/decline", status_code=status.HTTP_200_OK)
async def decline_invitation(
    invitation_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.respond_to_invitation(user.student_profile, invitation_id, accept=False)
    return {"message": "Class invitation declined."}


# ── Roster & Student Operations ──────────────────────────────────────────────

@router.get("/{class_id}/roster", response_model=PaginatedRosterResponse)
async def get_class_roster(
    class_id: str,
    q: Optional[str] = Query(None, description="Search by name, public ID, or email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    return await service.get_class_roster(
        user.teacher_profile, class_id=class_id, query=q, page=page, page_size=page_size
    )


@router.delete("/{class_id}/roster/{student_id}", status_code=status.HTTP_200_OK)
async def remove_student_from_class(
    class_id: str,
    student_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.remove_student_from_class(user.teacher_profile, class_id, student_id)
    return {"message": "Student removed from class roster. Historical records preserved."}


@router.post("/{class_id}/leave", status_code=status.HTTP_200_OK)
async def leave_class(
    class_id: str,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.student_leave_class(user.student_profile, class_id)
    return {"message": "You have left the class. Historical attendance and marks remain preserved."}


@router.get("/student/my-classes", response_model=List[StudentClassItem])
async def list_student_classes(
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    return await service.list_student_classes(user.student_profile)


# ── Teacher-to-Teacher Sharing ───────────────────────────────────────────────

@router.post("/{class_id}/shares", response_model=ShareClassResponse, status_code=status.HTTP_201_CREATED)
async def invite_teacher_share(
    class_id: str,
    req: ShareClassRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    share, cg, target_t = await service.invite_teacher_share(user.teacher_profile, class_id, req)
    return ShareClassResponse(
        id=share.id,
        class_group_id=share.class_group_id,
        class_name=cg.name,
        owner_name=user.teacher_profile.full_name,
        shared_with_id=share.shared_with_id,
        shared_with_name=target_t.full_name,
        shared_with_public_id=target_t.public_id,
        permission=share.permission,
        status=share.status,
        subject_offering=share.subject_offering,
    )


@router.get("/shares/pending", response_model=List[ShareClassResponse])
async def list_pending_shares(
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    shares = await service.list_pending_shares(user.teacher_profile)
    return [
        ShareClassResponse(
            id=s.id,
            class_group_id=s.class_group_id,
            class_name=s.class_group.name,
            owner_name=s.class_group.owner.full_name,
            shared_with_id=s.shared_with_id,
            shared_with_name=user.teacher_profile.full_name,
            shared_with_public_id=user.teacher_profile.public_id,
            permission=s.permission,
            status=s.status,
            subject_offering=s.subject_offering,
        )
        for s in shares
    ]


@router.post("/shares/{share_id}/accept", status_code=status.HTTP_200_OK)
async def accept_share(
    share_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.respond_to_share(user.teacher_profile, share_id, accept=True)
    return {"message": "Shared class access accepted."}


@router.post("/shares/{share_id}/decline", status_code=status.HTTP_200_OK)
async def decline_share(
    share_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.respond_to_share(user.teacher_profile, share_id, accept=False)
    return {"message": "Shared class invitation declined."}


@router.delete("/{class_id}/shares/{share_id}", status_code=status.HTTP_200_OK)
async def revoke_share(
    class_id: str,
    share_id: str,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    await service.revoke_share(user.teacher_profile, class_id, share_id)
    return {"message": "Collaborator access revoked successfully."}


# ── Class Discussion / Chat ──────────────────────────────────────────────────

@router.get("/{class_id}/messages", response_model=List[ClassMessageResponse])
async def get_class_messages(
    class_id: str,
    limit: int = Query(100, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    messages = await service.get_class_messages(user, class_id, limit=limit)
    return [
        ClassMessageResponse(
            id=m.id,
            class_group_id=m.class_group_id,
            sender_user_id=m.sender_user_id,
            sender_name=m.sender_name,
            sender_role=m.sender_role,
            sender_public_id=m.sender_public_id,
            content=m.content,
            created_at=m.created_at.isoformat() if hasattr(m.created_at, "isoformat") else str(m.created_at),
        )
        for m in messages
    ]


@router.post("/{class_id}/messages", response_model=ClassMessageResponse, status_code=status.HTTP_201_CREATED)
async def post_class_message(
    class_id: str,
    req: CreateClassMessageRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ClassGroupService(db)
    msg = await service.create_class_message(user, class_id, req)
    return ClassMessageResponse(
        id=msg.id,
        class_group_id=msg.class_group_id,
        sender_user_id=msg.sender_user_id,
        sender_name=msg.sender_name,
        sender_role=msg.sender_role,
        sender_public_id=msg.sender_public_id,
        content=msg.content,
        created_at=msg.created_at.isoformat() if hasattr(msg.created_at, "isoformat") else str(msg.created_at),
    )
