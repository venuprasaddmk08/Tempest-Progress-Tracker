"""
app/dependencies/auth.py
────────────────────────
FastAPI dependencies for user authentication and role verification.
"""
from __future__ import annotations

from typing import Optional
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import decode_access_token
from app.dependencies.db import get_db
from app.models.enums import UserRole
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=True)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate Bearer access token and load the active authenticated user."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload:
        raise unauthorized

    user_id: Optional[str] = payload.get("sub")
    if not user_id:
        raise unauthorized

    stmt = (
        select(User)
        .where(User.id == user_id, User.is_active == True)
        .options(
            selectinload(User.student_profile),
            selectinload(User.teacher_profile),
        )
    )
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    if not user:
        raise unauthorized
    return user


async def require_student(user: User = Depends(get_current_user)) -> User:
    """Enforce that the authenticated user is a student."""
    if user.role != UserRole.student or not user.student_profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student privileges required.",
        )
    return user


async def require_teacher(user: User = Depends(get_current_user)) -> User:
    """Enforce that the authenticated user is a teacher."""
    if user.role != UserRole.teacher or not user.teacher_profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher privileges required.",
        )
    return user

