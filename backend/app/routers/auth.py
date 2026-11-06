"""
app/routers/auth.py
───────────────────
Authentication, Registration, Password Recovery, and Account Lifecycle Endpoints.
"""
from __future__ import annotations

from typing import Union
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user, require_student, require_teacher
from app.dependencies.db import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterResponse,
    RegisterStudentRequest,
    RegisterTeacherRequest,
    ResendOtpRequest,
    ResendOtpResponse,
    ResetPasswordRequest,
    StudentProfileResponse,
    TeacherProfileResponse,
    TokenResponse,
    UpdateStudentProfileRequest,
    UpdateTeacherProfileRequest,
    VerifyEmailConfirmRequest,
    VerifyEmailRequest,
    VerifyEmailResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.services.auth import AuthService
from app.services.rate_limiter import limiter

router = APIRouter(prefix="/auth", tags=["Authentication & Accounts"])


def _check_rate_limit(request: Request, action: str, max_attempts: int, window: int) -> None:
    client_ip = request.client.host if request.client else "127.0.0.1"
    key = f"{action}:{client_ip}"
    allowed, retry_after = limiter.is_allowed(key, max_attempts=max_attempts, window_seconds=window)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Try again in {retry_after} seconds.",
        )


# ── Registration ─────────────────────────────────────────────────────────────

@router.post("/register/student", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_student(
    req: RegisterStudentRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, "register", max_attempts=10, window=60)
    service = AuthService(db)
    user, profile = await service.register_student(req)
    return RegisterResponse(
        message="Student registration successful.",
        public_id=profile.public_id,
        email=user.email,
        role=user.role,
        full_name=profile.full_name,
    )


@router.post("/register/teacher", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_teacher(
    req: RegisterTeacherRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, "register", max_attempts=10, window=60)
    service = AuthService(db)
    user, profile = await service.register_teacher(req)
    return RegisterResponse(
        message="Teacher registration successful.",
        public_id=profile.public_id,
        email=user.email,
        role=user.role,
        full_name=profile.full_name,
    )


# ── Login & Session ──────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
async def login(
    req: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, "login", max_attempts=10, window=60)
    service = AuthService(db)
    return await service.login(req)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    req: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    return await service.refresh_tokens(req.refresh_token)


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    req: LogoutRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.logout(user, req.refresh_token)
    return {"message": "Logged out successfully."}


# ── Password Recovery ────────────────────────────────────────────────────────

@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    req: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, f"forgot_pwd:{req.email}", max_attempts=5, window=300)
    service = AuthService(db)
    await service.initiate_forgot_password(req)
    return ForgotPasswordResponse(
        message="If an account with this email exists, a verification code has been sent."
    )


@router.post("/verify-otp", response_model=VerifyOtpResponse)
async def verify_otp(
    req: VerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, f"verify_otp:{req.email}", max_attempts=5, window=300)
    service = AuthService(db)
    reset_grant = await service.verify_otp(req)
    return VerifyOtpResponse(
        message="Code verified successfully.",
        reset_grant=reset_grant,
    )


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(
    req: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.reset_password(req)
    return {"message": "Password has been reset successfully. Please log in with your new password."}


# ── Aliases & Endpoints matching Section 8 Specification ─────────────────────

@router.post("/password/forgot", response_model=ForgotPasswordResponse)
async def password_forgot(
    req: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await forgot_password(req, request, db)


@router.post("/password/reset/verify", response_model=VerifyOtpResponse)
async def password_reset_verify(
    req: VerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await verify_otp(req, request, db)


@router.post("/password/reset/complete", status_code=status.HTTP_200_OK)
async def password_reset_complete(
    req: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    return await reset_password(req, db)


@router.post("/verify-email/request", status_code=status.HTTP_200_OK)
async def request_email_verification(
    req: VerifyEmailRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, f"req_verify:{req.email}", max_attempts=5, window=300)
    service = AuthService(db)
    await service.request_email_verification(req.email)
    return {"message": "If this account is unverified, a verification code has been sent."}


@router.post("/verify-email/confirm", response_model=VerifyEmailResponse, status_code=status.HTTP_200_OK)
async def confirm_email_verification(
    req: VerifyEmailConfirmRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, f"confirm_verify:{req.email}", max_attempts=5, window=300)
    service = AuthService(db)
    assigned_id = await service.confirm_email_verification(req.email, req.otp)
    return VerifyEmailResponse(
        message="Email successfully verified.",
        email=req.email,
        is_verified=True,
        public_id=assigned_id,
    )


@router.post("/otp/resend", response_model=ResendOtpResponse, status_code=status.HTTP_200_OK)
async def resend_otp(
    req: ResendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    _check_rate_limit(request, f"resend_otp:{req.email}", max_attempts=5, window=300)
    service = AuthService(db)
    cooldown = await service.resend_otp(req.email, req.purpose)
    return ResendOtpResponse(
        message="A new verification code has been sent if the account exists.",
        cooldown_seconds=cooldown,
    )


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    req: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.change_password(user, req)
    return {"message": "Password changed successfully."}


# ── Profile & Account Lifecycle ──────────────────────────────────────────────

@router.get("/me", response_model=Union[StudentProfileResponse, TeacherProfileResponse])
async def get_my_profile(user: User = Depends(get_current_user)):
    if user.role == UserRole.student and user.student_profile:
        return StudentProfileResponse(
            public_id=user.student_profile.public_id,
            email=user.email,
            role=user.role,
            full_name=user.student_profile.full_name,
            phone=user.student_profile.phone,
            department=user.student_profile.department,
            year_of_study=user.student_profile.year_of_study,
        )
    elif user.role == UserRole.teacher and user.teacher_profile:
        return TeacherProfileResponse(
            public_id=user.teacher_profile.public_id,
            email=user.email,
            role=user.role,
            full_name=user.teacher_profile.full_name,
            phone=user.teacher_profile.phone,
            department=user.teacher_profile.department,
            subject_specialisation=user.teacher_profile.subject_specialisation,
        )
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")


@router.patch("/me/student", response_model=StudentProfileResponse)
async def update_student_profile(
    req: UpdateStudentProfileRequest,
    user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    profile = await service.update_student_profile(user, req)
    return StudentProfileResponse(
        public_id=profile.public_id,
        email=user.email,
        role=user.role,
        full_name=profile.full_name,
        phone=profile.phone,
        department=profile.department,
        year_of_study=profile.year_of_study,
    )


@router.patch("/me/teacher", response_model=TeacherProfileResponse)
async def update_teacher_profile(
    req: UpdateTeacherProfileRequest,
    user: User = Depends(require_teacher),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    profile = await service.update_teacher_profile(user, req)
    return TeacherProfileResponse(
        public_id=profile.public_id,
        email=user.email,
        role=user.role,
        full_name=profile.full_name,
        phone=profile.phone,
        department=profile.department,
        subject_specialisation=profile.subject_specialisation,
    )


@router.delete("/me", status_code=status.HTTP_200_OK)
async def delete_account(
    req: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.delete_account(user, req)
    return {"message": "Account successfully deleted."}

