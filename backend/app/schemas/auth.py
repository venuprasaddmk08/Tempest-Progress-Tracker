"""
app/schemas/auth.py
───────────────────
Pydantic schemas for authentication and account management.
Guarantees password hashes, OTPs, and private keys are never exposed in responses.
"""
from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import UserRole


# ── Registration ─────────────────────────────────────────────────────────────

class RegisterStudentRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(..., min_length=8)
    password_confirmation: str
    phone: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = Field(None, max_length=100)
    year_of_study: Optional[int] = Field(None, ge=1, le=8)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password_confirmation")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


class RegisterTeacherRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(..., min_length=8)
    password_confirmation: str
    phone: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = Field(None, max_length=100)
    subject_specialisation: Optional[str] = Field(None, max_length=200)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password_confirmation")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


class RegisterResponse(BaseModel):
    message: str
    public_id: Optional[str] = Field(None, description="Assigned public ID (or None if verification pending)")
    email: str
    role: UserRole
    full_name: str


# ── Login & Tokens ───────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Email address or Public ID (S###### / T######)")
    password: str = Field(..., min_length=1)
    role: UserRole = Field(..., description="Selected role on login screen")

    @field_validator("identifier")
    @classmethod
    def normalise_identifier(cls, v: str) -> str:
        return v.strip()


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    public_id: str
    role: UserRole
    email: str
    full_name: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


# ── Password Recovery (Forgot Password & OTP) ────────────────────────────────

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()


class ForgotPasswordResponse(BaseModel):
    message: str


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("otp")
    @classmethod
    def clean_otp(cls, v: str) -> str:
        return v.strip()


class VerifyOtpResponse(BaseModel):
    message: str
    reset_grant: str


class VerifyEmailRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()


class VerifyEmailConfirmRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("otp")
    @classmethod
    def clean_otp(cls, v: str) -> str:
        return v.strip()


class VerifyEmailResponse(BaseModel):
    message: str
    email: str
    is_verified: bool
    public_id: Optional[str] = Field(None, description="Assigned public ID upon successful verification")


class ResendOtpRequest(BaseModel):
    email: EmailStr
    purpose: str = Field("password_reset", description="Purpose: password_reset or email_verification")

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()


class ResendOtpResponse(BaseModel):
    message: str
    cooldown_seconds: int


class ResetPasswordRequest(BaseModel):
    reset_grant: str
    new_password: str = Field(..., min_length=8)
    new_password_confirmation: str

    @field_validator("new_password_confirmation")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match.")
        return v


# Aliases for Section 8 specification
PasswordResetVerifyRequest = VerifyOtpRequest
PasswordResetCompleteRequest = ResetPasswordRequest


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)
    new_password_confirmation: str

    @field_validator("new_password_confirmation")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match.")
        return v


# ── Profiles ─────────────────────────────────────────────────────────────────

class StudentProfileResponse(BaseModel):
    public_id: str
    email: str
    role: UserRole
    full_name: str
    phone: Optional[str] = None
    department: Optional[str] = None
    year_of_study: Optional[int] = None


class TeacherProfileResponse(BaseModel):
    public_id: str
    email: str
    role: UserRole
    full_name: str
    phone: Optional[str] = None
    department: Optional[str] = None
    subject_specialisation: Optional[str] = None


class UpdateStudentProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=200)
    phone: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = Field(None, max_length=100)
    year_of_study: Optional[int] = Field(None, ge=1, le=8)


class UpdateTeacherProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=200)
    phone: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = Field(None, max_length=100)
    subject_specialisation: Optional[str] = Field(None, max_length=200)


class DeleteAccountRequest(BaseModel):
    password: str = Field(..., description="Confirmation challenge: current account password")

