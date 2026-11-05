"""
app/services/id_gen.py
──────────────────────
Collision-safe public ID generation for students and teachers.

Format:
  Student: S + 6 digits zero-padded, e.g. S012345
  Teacher: T + 6 digits zero-padded, e.g. T987654

Strategy:
  1. Pick a random 6-digit integer.
  2. Attempt INSERT; if a UniqueConstraint violation occurs, retry.
  3. Max retries: 10 (expected collisions approach zero well before that
     with ~900_000 possible values in a typical institution).

The generation itself is in this module; the calling service (phase 03
auth service) passes the session and profile model class.
"""
from __future__ import annotations

import random
import string
from typing import Type

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def generate_student_public_id(session: AsyncSession) -> str:
    return await _generate("S", session, "student_profiles")


async def generate_teacher_public_id(session: AsyncSession) -> str:
    return await _generate("T", session, "teacher_profiles")


async def _generate(prefix: str, session: AsyncSession, table_name: str) -> str:
    from sqlalchemy import text

    max_retries = 10
    for attempt in range(max_retries):
        candidate = f"{prefix}{random.randint(0, 999_999):06d}"
        result = await session.execute(
            text(f"SELECT 1 FROM {table_name} WHERE public_id = :pid"),
            {"pid": candidate},
        )
        if result.first() is None:
            return candidate
    raise RuntimeError(
        f"Could not generate a unique public_id with prefix '{prefix}' "
        f"after {max_retries} attempts. This may indicate the ID space is exhausted."
    )

