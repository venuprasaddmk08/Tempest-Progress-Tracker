"""phase-06-attendance-audits-and-notices

Revision ID: da320eae6fb5
Revises: 0c6b3b5a32e4
Create Date: 2026-11-05 23:48:18.398518

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'da320eae6fb5'
down_revision: Union[str, Sequence[str], None] = '0c6b3b5a32e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'attendance_correction_audits',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('attendance_record_id', sa.String(length=36), nullable=False),
        sa.Column('actor_id', sa.String(length=36), nullable=True),
        sa.Column('from_state', sa.String(length=16), nullable=False),
        sa.Column('to_state', sa.String(length=16), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['attendance_record_id'], ['attendance_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('attendance_correction_audits', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_attendance_correction_audits_attendance_record_id'), ['attendance_record_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_attendance_correction_audits_deleted_at'), ['deleted_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_attendance_correction_audits_id'), ['id'], unique=False)

    op.create_table(
        'absence_notices',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('student_id', sa.String(length=36), nullable=False),
        sa.Column('attendance_record_id', sa.String(length=36), nullable=False),
        sa.Column('notice_date', sa.String(length=10), nullable=False),
        sa.Column('subject', sa.String(length=200), nullable=True),
        sa.Column('period_number', sa.Integer(), nullable=True),
        sa.Column('expires_at', sa.String(length=32), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['student_id'], ['student_profiles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['attendance_record_id'], ['attendance_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('absence_notices', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_absence_notices_student_id'), ['student_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_absence_notices_attendance_record_id'), ['attendance_record_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_absence_notices_notice_date'), ['notice_date'], unique=False)
        batch_op.create_index(batch_op.f('ix_absence_notices_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index('ix_absence_notice_student_active', ['student_id', 'is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_absence_notices_deleted_at'), ['deleted_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_absence_notices_id'), ['id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('absence_notices', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_absence_notices_id'))
        batch_op.drop_index(batch_op.f('ix_absence_notices_deleted_at'))
        batch_op.drop_index('ix_absence_notice_student_active')
        batch_op.drop_index(batch_op.f('ix_absence_notices_expires_at'))
        batch_op.drop_index(batch_op.f('ix_absence_notices_notice_date'))
        batch_op.drop_index(batch_op.f('ix_absence_notices_attendance_record_id'))
        batch_op.drop_index(batch_op.f('ix_absence_notices_student_id'))

    op.drop_table('absence_notices')

    with op.batch_alter_table('attendance_correction_audits', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_attendance_correction_audits_id'))
        batch_op.drop_index(batch_op.f('ix_attendance_correction_audits_deleted_at'))
        batch_op.drop_index(batch_op.f('ix_attendance_correction_audits_attendance_record_id'))

    op.drop_table('attendance_correction_audits')
