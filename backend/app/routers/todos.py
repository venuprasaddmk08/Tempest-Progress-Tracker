"""
app/routers/todos.py
────────────────────
API routes for personal to-do task management.
Scoped strictly to the authenticated user (students and teachers).
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.user import User
from app.schemas.productivity import (
    TodoCreateRequest,
    TodoResponse,
    TodoUpdateRequest,
)
from app.services.productivity import ProductivityService

router = APIRouter(prefix="/todos", tags=["Personal Todos"])


@router.post("", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
async def create_todo(
    req: TodoCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new personal to-do item for the authenticated user."""
    service = ProductivityService(db)
    return await service.create_todo(user, req)


@router.get("", response_model=List[TodoResponse])
async def list_todos(
    status: Optional[str] = Query(None, description="pending, completed"),
    priority: Optional[str] = Query(None, description="low, medium, high, urgent"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List personal to-do items owned by the authenticated user."""
    service = ProductivityService(db)
    return await service.list_todos(user, status=status, priority=priority, limit=limit, offset=offset)


@router.patch("/{todo_id}", response_model=TodoResponse)
async def update_todo(
    todo_id: str,
    req: TodoUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a personal to-do item owned by the authenticated user."""
    service = ProductivityService(db)
    return await service.update_todo(user, todo_id, req)


@router.post("/{todo_id}/complete", response_model=TodoResponse)
async def complete_todo(
    todo_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a personal to-do item as completed."""
    service = ProductivityService(db)
    return await service.complete_todo(user, todo_id)


@router.post("/{todo_id}/reopen", response_model=TodoResponse)
async def reopen_todo(
    todo_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reopen a completed personal to-do item."""
    service = ProductivityService(db)
    return await service.reopen_todo(user, todo_id)


@router.delete("/{todo_id}")
async def delete_todo(
    todo_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a personal to-do item owned by the authenticated user."""
    service = ProductivityService(db)
    return await service.delete_todo(user, todo_id)
