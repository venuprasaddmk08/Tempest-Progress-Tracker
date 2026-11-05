"""phase-07-leave-requests-lifecycle

Revision ID: 41639d42436f
Revises: da320eae6fb5
Create Date: 2026-11-06 00:06:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '41639d42436f'
down_revision: Union[str, Sequence[str], None] = 'da320eae6fb5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('leave_requests', schema=None) as batch_op:
        batch_op.add_column(sa.Column('start_date', sa.String(length=10), nullable=True, comment='YYYY-MM-DD'))
        batch_op.add_column(sa.Column('end_date', sa.String(length=10), nullable=True, comment='YYYY-MM-DD'))
        batch_op.add_column(sa.Column('decision_reason', sa.Text(), nullable=True))
        batch_op.alter_column('leave_date', existing_type=sa.String(length=10), nullable=True)
        batch_op.alter_column('status', existing_type=sa.String(length=16), type_=sa.String(length=32))
        batch_op.create_index('ix_leave_requests_start_date', ['start_date'], unique=False)
        batch_op.create_index('ix_leave_requests_end_date', ['end_date'], unique=False)

    with op.batch_alter_table('leave_audit_entries', schema=None) as batch_op:
        batch_op.alter_column('from_status', existing_type=sa.String(length=16), type_=sa.String(length=32))
        batch_op.alter_column('to_status', existing_type=sa.String(length=16), type_=sa.String(length=32))


def downgrade() -> None:
    with op.batch_alter_table('leave_audit_entries', schema=None) as batch_op:
        batch_op.alter_column('to_status', existing_type=sa.String(length=32), type_=sa.String(length=16))
        batch_op.alter_column('from_status', existing_type=sa.String(length=32), type_=sa.String(length=16))

    with op.batch_alter_table('leave_requests', schema=None) as batch_op:
        batch_op.drop_index('ix_leave_requests_end_date')
        batch_op.drop_index('ix_leave_requests_start_date')
        batch_op.alter_column('status', existing_type=sa.String(length=32), type_=sa.String(length=16))
        batch_op.alter_column('leave_date', existing_type=sa.String(length=10), nullable=False)
        batch_op.drop_column('decision_reason')
        batch_op.drop_column('end_date')
        batch_op.drop_column('start_date')

