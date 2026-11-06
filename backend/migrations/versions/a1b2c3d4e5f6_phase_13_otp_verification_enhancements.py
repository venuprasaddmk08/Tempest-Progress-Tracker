"""phase-13-otp-verification-enhancements

Revision ID: a1b2c3d4e5f6
Revises: f71eac47ab10
Create Date: 2026-11-06 10:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f71eac47ab10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('otp_purpose', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('otp_attempts', sa.Integer(), server_default='0', nullable=False))
        batch_op.add_column(sa.Column('otp_created_at', sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('otp_created_at')
        batch_op.drop_column('otp_attempts')
        batch_op.drop_column('otp_purpose')

