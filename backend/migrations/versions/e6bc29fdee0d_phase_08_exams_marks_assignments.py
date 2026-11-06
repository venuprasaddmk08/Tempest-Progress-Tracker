"""phase-08-exams-marks-assignments

Revision ID: e6bc29fdee0d
Revises: 41639d42436f
Create Date: 2026-11-06 00:28:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e6bc29fdee0d'
down_revision: Union[str, Sequence[str], None] = '41639d42436f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update exams
    with op.batch_alter_table('exams', schema=None) as batch_op:
        batch_op.add_column(sa.Column('academic_term', sa.String(length=100), nullable=True, comment='e.g. Semester 1, Fall 2026'))
        batch_op.add_column(sa.Column('status', sa.String(length=20), server_default='draft', nullable=False))
        batch_op.add_column(sa.Column('published_at', sa.String(length=32), nullable=True))
        batch_op.create_index('ix_exam_class_status', ['class_group_id', 'status'], unique=False)
        batch_op.create_index('ix_exams_status', ['status'], unique=False)

    # 2. Update exam_marks
    with op.batch_alter_table('exam_marks', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_published', sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.add_column(sa.Column('published_at', sa.String(length=32), nullable=True))
        batch_op.create_index('ix_exammark_exam_published', ['exam_id', 'is_published'], unique=False)

    # 3. Create exam_mark_audits
    op.create_table(
        'exam_mark_audits',
        sa.Column('exam_mark_id', sa.String(length=36), nullable=False),
        sa.Column('actor_id', sa.String(length=36), nullable=True),
        sa.Column('previous_marks', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('new_marks', sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['exam_mark_id'], ['exam_marks.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('exam_mark_audits', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_exam_mark_audits_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_exam_mark_audits_deleted_at'), ['deleted_at'], unique=False)
        batch_op.create_index('ix_exammark_audit_mark', ['exam_mark_id'], unique=False)

    # 4. Update assignments
    with op.batch_alter_table('assignments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('subject', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('status', sa.String(length=20), server_default='draft', nullable=False))
        batch_op.add_column(sa.Column('attachment_title', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('attachment_url', sa.String(length=1024), nullable=True))
        batch_op.add_column(sa.Column('published_at', sa.String(length=32), nullable=True))
        batch_op.create_index('ix_assignment_class_status', ['class_group_id', 'status'], unique=False)
        batch_op.create_index('ix_assignments_status', ['status'], unique=False)

    # 5. Update assignment_submissions
    with op.batch_alter_table('assignment_submissions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_completed', sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.add_column(sa.Column('completed_at', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('submission_content', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('attachment_url', sa.String(length=1024), nullable=True))
        batch_op.create_index('ix_submission_student_completed', ['student_id', 'is_completed'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('assignment_submissions', schema=None) as batch_op:
        batch_op.drop_index('ix_submission_student_completed')
        batch_op.drop_column('attachment_url')
        batch_op.drop_column('submission_content')
        batch_op.drop_column('completed_at')
        batch_op.drop_column('is_completed')

    with op.batch_alter_table('assignments', schema=None) as batch_op:
        batch_op.drop_index('ix_assignments_status')
        batch_op.drop_index('ix_assignment_class_status')
        batch_op.drop_column('published_at')
        batch_op.drop_column('attachment_url')
        batch_op.drop_column('attachment_title')
        batch_op.drop_column('status')
        batch_op.drop_column('subject')

    op.drop_table('exam_mark_audits')

    with op.batch_alter_table('exam_marks', schema=None) as batch_op:
        batch_op.drop_index('ix_exammark_exam_published')
        batch_op.drop_column('published_at')
        batch_op.drop_column('is_published')

    with op.batch_alter_table('exams', schema=None) as batch_op:
        batch_op.drop_index('ix_exams_status')
        batch_op.drop_index('ix_exam_class_status')
        batch_op.drop_column('published_at')
        batch_op.drop_column('status')
        batch_op.drop_column('academic_term')

