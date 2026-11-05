"""
app/services/auth.py
────────────────────
Business logic for registration, authentication, tokens, OTP recovery, and profiles.
Routes delegate entirely to this service layer.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Union

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    generate_six_digit_otp,
    hash_otp,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_otp_hash,
    verify_password,
)
from app.models.enums import UserRole
from app.models.user import RefreshToken, StudentProfile, TeacherProfile, User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterStudentRequest,
    RegisterTeacherRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateStudentProfileRequest,
    UpdateTeacherProfileRequest,
    VerifyOtpRequest,
)
from app.services.email import send_otp_email
from app.services.id_gen import generate_student_public_id, generate_teacher_public_id

log = logging.getLogger("tempest.auth")


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Registration ─────────────────────────────────────────────────────────

    async def register_student(self, req: RegisterStudentRequest) -> Tuple[User, StudentProfile]:
        pwd_err = validate_password_policy(req.password)
        if pwd_err:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pwd_err)

        # Check unique email
        existing = await self.db.execute(select(User).where(User.email == req.email))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

        user = User(
            email=req.email,
            hashed_password=hash_password(req.password),
            role=UserRole.student,
            is_active=True,
            is_verified=True,  # Activated upon registration
        )
        self.db.add(user)
        await self.db.flush()

        public_id = await generate_student_public_id(self.db)
        profile = StudentProfile(
            user_id=user.id,
            public_id=public_id,
            full_name=req.full_name,
            phone=req.phone,
            department=req.department,
            year_of_study=req.year_of_study,
        )
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(user)
        await self.db.refresh(profile)

        log.info(f"Student registered: public_id={public_id} email={user.email}")
        return user, profile

    async def register_teacher(self, req: RegisterTeacherRequest) -> Tuple[User, TeacherProfile]:
        pwd_err = validate_password_policy(req.password)
        if pwd_err:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pwd_err)

        existing = await self.db.execute(select(User).where(User.email == req.email))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

        user = User(
            email=req.email,
            hashed_password=hash_password(req.password),
            role=UserRole.teacher,
            is_active=True,
            is_verified=True,
        )
        self.db.add(user)
        await self.db.flush()

        public_id = await generate_teacher_public_id(self.db)
        profile = TeacherProfile(
            user_id=user.id,
            public_id=public_id,
            full_name=req.full_name,
            phone=req.phone,
            department=req.department,
            subject_specialisation=req.subject_specialisation,
        )
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(user)
        await self.db.refresh(profile)

        log.info(f"Teacher registered: public_id={public_id} email={user.email}")
        return user, profile

    # ── Login ─────────────────────────────────────────────────────────────────

    async def login(self, req: LoginRequest) -> TokenResponse:
        generic_error = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials or account role.",
        )

        identifier = req.identifier
        # Find user either by email or by associated profile's public_id
        stmt = (
            select(User)
            .outerjoin(StudentProfile, User.id == StudentProfile.user_id)
            .outerjoin(TeacherProfile, User.id == TeacherProfile.user_id)
            .where(
                or_(
                    User.email == identifier.lower(),
                    StudentProfile.public_id == identifier.upper(),
                    TeacherProfile.public_id == identifier.upper(),
                )
            )
            .options(
                selectinload(User.student_profile),
                selectinload(User.teacher_profile),
            )
        )
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            log.warning(f"Failed login attempt for identifier={identifier}")
            raise generic_error

        # Role enforcement: Reject attempt to log in as teacher with student account, etc.
        if user.role != req.role:
            log.warning(f"Role mismatch for user_id={user.id}: expected {req.role}, actual {user.role}")
            raise generic_error

        if not verify_password(req.password, user.hashed_password):
            log.warning(f"Invalid password for user_id={user.id}")
            raise generic_error

        public_id, full_name = self._get_profile_meta(user)
        token_res = await self._issue_token_pair(user, public_id, full_name)
        log.info(f"User logged in: user_id={user.id} role={user.role} public_id={public_id}")
        return token_res

    # ── Tokens (Refresh & Logout) ─────────────────────────────────────────────

    async def refresh_tokens(self, raw_refresh_token: str) -> TokenResponse:
        invalid_err = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )
        t_hash = hash_token(raw_refresh_token)

        stmt = (
            select(RefreshToken)
            .where(RefreshToken.token_hash == t_hash, RefreshToken.revoked == False)
            .options(
                selectinload(RefreshToken.user).selectinload(User.student_profile),
                selectinload(RefreshToken.user).selectinload(User.teacher_profile),
            )
        )
        res = await self.db.execute(stmt)
        token_record = res.scalar_one_or_none()

        if not token_record:
            raise invalid_err

        # Check expiry
        now_iso = datetime.now(timezone.utc).isoformat()
        if token_record.expires_at < now_iso or not token_record.user.is_active:
            token_record.revoked = True
            await self.db.commit()
            raise invalid_err

        # Rotate refresh token: revoke current
        token_record.revoked = True
        user = token_record.user
        public_id, full_name = self._get_profile_meta(user)
        token_res = await self._issue_token_pair(user, public_id, full_name)
        await self.db.commit()
        return token_res

    async def logout(self, user: User, raw_refresh_token: Optional[str] = None) -> None:
        if raw_refresh_token:
            t_hash = hash_token(raw_refresh_token)
            stmt = select(RefreshToken).where(RefreshToken.token_hash == t_hash)
            res = await self.db.execute(stmt)
            tok = res.scalar_one_or_none()
            if tok and tok.user_id == user.id:
                tok.revoked = True
                await self.db.commit()
        else:
            # Revoke all refresh tokens for this user
            await self.db.execute(
                delete(RefreshToken).where(RefreshToken.user_id == user.id)
            )
            await self.db.commit()
        log.info(f"User logged out: user_id={user.id}")

    # ── Password Recovery (OTP & Reset) ───────────────────────────────────────

    async def initiate_forgot_password(self, req: ForgotPasswordRequest) -> None:
        stmt = select(User).where(User.email == req.email, User.is_active == True)
        res = await self.db.execute(stmt)
        user = res.scalar_one_or_none()

        # Generic safe response even if email doesn't exist
        if not user:
            log.info(f"Forgot password requested for non-existent email: {req.email}")
            return

        otp = generate_six_digit_otp()
        user.otp_hash = hash_otp(otp)
        # 10 minute OTP lifetime
        expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
        user.otp_expires_at = expiry.isoformat()
        await self.db.commit()

        await send_otp_email(to_email=user.email, otp=otp, purpose="Password Reset")
        log.info(f"Password reset OTP issued for user_id={user.id}")

    async def verify_otp(self, req: VerifyOtpRequest) -> str:
        invalid_err = HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )
        stmt = select(User).where(User.email == req.email, User.is_active == True)
        res = await self.db.execute(stmt)
        user = res.scalar_one_or_none()

        if not user or not user.otp_hash or not user.otp_expires_at:
            raise invalid_err

        now_iso = datetime.now(timezone.utc).isoformat()
        if user.otp_expires_at < now_iso:
            user.otp_hash = None
            user.otp_expires_at = None
            await self.db.commit()
            raise invalid_err

        if not verify_otp_hash(req.otp, user.otp_hash):
            raise invalid_err

        # OTP verified! Clear OTP to prevent replay
        user.otp_hash = None
        user.otp_expires_at = None
        await self.db.commit()

        # Issue short-lived password reset grant JWT (10 min expiry)
        grant = create_access_token(
            data={"sub": user.id, "purpose": "password_reset", "email": user.email},
            expires_delta=timedelta(minutes=10),
        )
        return grant

    async def reset_password(self, req: ResetPasswordRequest) -> None:
        payload = decode_access_token(req.reset_grant)
        if not payload or payload.get("purpose") != "password_reset":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired password reset grant.",
            )

        pwd_err = validate_password_policy(req.new_password)
        if pwd_err:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pwd_err)

        user_id = payload.get("sub")
        user = await self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account not found.")

        user.hashed_password = hash_password(req.new_password)
        # Revoke all existing refresh sessions
        await self.db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        await self.db.commit()
        log.info(f"Password reset successfully completed for user_id={user.id}")

    async def change_password(self, user: User, req: ChangePasswordRequest) -> None:
        if not verify_password(req.current_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )

        pwd_err = validate_password_policy(req.new_password)
        if pwd_err:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pwd_err)

        user.hashed_password = hash_password(req.new_password)
        await self.db.commit()
        log.info(f"Password changed for user_id={user.id}")

    # ── Profile Updates & Deletion ───────────────────────────────────────────

    async def update_student_profile(
        self, user: User, req: UpdateStudentProfileRequest
    ) -> StudentProfile:
        stmt = select(StudentProfile).where(StudentProfile.user_id == user.id)
        res = await self.db.execute(stmt)
        profile = res.scalar_one_or_none()
        if not profile:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")

        if req.full_name is not None:
            profile.full_name = req.full_name
        if req.phone is not None:
            profile.phone = req.phone
        if req.department is not None:
            profile.department = req.department
        if req.year_of_study is not None:
            profile.year_of_study = req.year_of_study

        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def update_teacher_profile(
        self, user: User, req: UpdateTeacherProfileRequest
    ) -> TeacherProfile:
        stmt = select(TeacherProfile).where(TeacherProfile.user_id == user.id)
        res = await self.db.execute(stmt)
        profile = res.scalar_one_or_none()
        if not profile:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher profile not found.")

        if req.full_name is not None:
            profile.full_name = req.full_name
        if req.phone is not None:
            profile.phone = req.phone
        if req.department is not None:
            profile.department = req.department
        if req.subject_specialisation is not None:
            profile.subject_specialisation = req.subject_specialisation

        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def delete_account(self, user: User, req: DeleteAccountRequest) -> None:
        if not verify_password(req.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Incorrect confirmation password. Account deletion aborted.",
            )

        # Deleting User triggers cascade on profile, refresh tokens, notifications, memberships, etc.
        await self.db.delete(user)
        await self.db.commit()
        log.info(f"Account completely deleted: user_id={user.id} email={user.email}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_profile_meta(self, user: User) -> Tuple[str, str]:
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        if role_val == "student" and user.student_profile:
            return user.student_profile.public_id, user.student_profile.full_name
        elif role_val == "teacher" and user.teacher_profile:
            return user.teacher_profile.public_id, user.teacher_profile.full_name
        return "UNKNOWN", "User"

    async def _issue_token_pair(
        self, user: User, public_id: str, full_name: str
    ) -> TokenResponse:
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        access_token = create_access_token(
            data={"sub": user.id, "role": role_val, "public_id": public_id}
        )

        raw_refresh = generate_opaque_token()
        now = datetime.now(timezone.utc)
        expires = now + timedelta(seconds=settings.REFRESH_TOKEN_EXPIRE_SECONDS)

        refresh_row = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            issued_at=now.isoformat(),
            expires_at=expires.isoformat(),
            revoked=False,
        )
        self.db.add(refresh_row)
        await self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
            public_id=public_id,
            role=user.role,
            email=user.email,
            full_name=full_name,
        )
