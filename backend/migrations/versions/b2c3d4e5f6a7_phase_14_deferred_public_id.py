"""phase-14-deferred-public-id-until-email-verified

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-06 14:35:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.alter_column('public_id',
                              existing_type=sa.String(length=8),
                              nullable=True)

    with op.batch_alter_table('teacher_profiles', schema=None) as batch_op:
        batch_op.alter_column('public_id',
                              existing_type=sa.String(length=8),
                              nullable=True)


def downgrade() -> None:
    with op.batch_alter_table('teacher_profiles', schema=None) as batch_op:
        batch_op.alter_column('public_id',
                              existing_type=sa.String(length=8),
                              nullable=False)

    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.alter_column('public_id',
                              existing_type=sa.String(length=8),
                              nullable=False)

