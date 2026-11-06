"""phase-09-productivity-timer-announcements

Revision ID: d60eabe0ebf9
Revises: e6bc29fdee0d
Create Date: 2026-11-06 08:12:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd60eabe0ebf9'
down_revision: Union[str, Sequence[str], None] = 'e6bc29fdee0d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update announcements table
    with op.batch_alter_table('announcements', schema=None) as batch_op:
        batch_op.add_column(sa.Column('target_scope', sa.String(length=20), server_default='class_specific', nullable=False))
        batch_op.add_column(sa.Column('status', sa.String(length=20), server_default='draft', nullable=False))
        batch_op.add_column(sa.Column('published_at', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('expires_at', sa.String(length=32), nullable=True))
        batch_op.create_index('ix_announcement_status_scope', ['status', 'target_scope'], unique=False)

    # 2. Create announcement_targets table
    op.create_table(
        'announcement_targets',
        sa.Column('announcement_id', sa.String(length=36), nullable=False),
        sa.Column('class_group_id', sa.String(length=36), nullable=False),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['announcement_id'], ['announcements.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['class_group_id'], ['class_groups.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('announcement_id', 'class_group_id', name='uq_announcement_target_class')
    )
    with op.batch_alter_table('announcement_targets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_announcement_targets_announcement_id'), ['announcement_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_announcement_targets_class_group_id'), ['class_group_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_announcement_targets_id'), ['id'], unique=False)

    # 3. Create announcement_audits table
    op.create_table(
        'announcement_audits',
        sa.Column('announcement_id', sa.String(length=36), nullable=False),
        sa.Column('actor_id', sa.String(length=36), nullable=True),
        sa.Column('action', sa.String(length=32), nullable=False),
        sa.Column('previous_data', sa.Text(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['announcement_id'], ['announcements.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('announcement_audits', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_announcement_audits_id'), ['id'], unique=False)
        batch_op.create_index('ix_announcement_audit_announcement', ['announcement_id'], unique=False)

    # 4. Create todo_items table
    op.create_table(
        'todo_items',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('title', sa.String(length=400), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('due_date', sa.String(length=10), nullable=True, comment='YYYY-MM-DD'),
        sa.Column('priority', sa.String(length=16), server_default='medium', nullable=False),
        sa.Column('status', sa.String(length=16), server_default='pending', nullable=False),
        sa.Column('completed_at', sa.String(length=32), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('todo_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_todo_items_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_todo_items_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_todo_items_due_date'), ['due_date'], unique=False)
        batch_op.create_index('ix_todo_user_status', ['user_id', 'status'], unique=False)
        batch_op.create_index('ix_todo_user_due', ['user_id', 'due_date'], unique=False)

    # 5. Create daily_goals table
    op.create_table(
        'daily_goals',
        sa.Column('student_id', sa.String(length=36), nullable=False),
        sa.Column('goal_date', sa.String(length=10), nullable=False, comment='YYYY-MM-DD'),
        sa.Column('title', sa.String(length=400), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_completed', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('completed_at', sa.String(length=32), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['student_id'], ['student_profiles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('daily_goals', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_daily_goals_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_daily_goals_student_id'), ['student_id'], unique=False)
        batch_op.create_index('ix_daily_goal_student_date', ['student_id', 'goal_date'], unique=False)
        batch_op.create_index('ix_daily_goal_student_completed', ['student_id', 'is_completed'], unique=False)

    # 6. Create timer_sessions table
    op.create_table(
        'timer_sessions',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('subject', sa.String(length=200), nullable=True),
        sa.Column('target_duration_seconds', sa.Integer(), server_default='1500', nullable=False),
        sa.Column('status', sa.String(length=20), server_default='configured', nullable=False),
        sa.Column('started_at', sa.String(length=32), nullable=True),
        sa.Column('last_resumed_at', sa.String(length=32), nullable=True),
        sa.Column('paused_at', sa.String(length=32), nullable=True),
        sa.Column('completed_at', sa.String(length=32), nullable=True),
        sa.Column('elapsed_seconds', sa.Integer(), server_default='0', nullable=False),
        sa.Column('break_type', sa.String(length=20), nullable=True),
        sa.Column('break_started_at', sa.String(length=32), nullable=True),
        sa.Column('break_duration_seconds', sa.Integer(), server_default='0', nullable=False),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('timer_sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_timer_sessions_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_timer_sessions_user_id'), ['user_id'], unique=False)
        batch_op.create_index('ix_timer_user_status', ['user_id', 'status'], unique=False)

    # 7. Create timer_preferences table
    op.create_table(
        'timer_preferences',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('default_duration_minutes', sa.Integer(), server_default='25', nullable=False),
        sa.Column('short_break_minutes', sa.Integer(), server_default='5', nullable=False),
        sa.Column('long_break_minutes', sa.Integer(), server_default='10', nullable=False),
        sa.Column('sound_enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_timer_preferences_user_id')
    )
    with op.batch_alter_table('timer_preferences', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_timer_preferences_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_timer_preferences_user_id'), ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('timer_preferences')
    op.drop_table('timer_sessions')
    op.drop_table('daily_goals')
    op.drop_table('todo_items')
    op.drop_table('announcement_audits')
    op.drop_table('announcement_targets')

    with op.batch_alter_table('announcements', schema=None) as batch_op:
        batch_op.drop_index('ix_announcement_status_scope')
        batch_op.drop_column('expires_at')
        batch_op.drop_column('published_at')
        batch_op.drop_column('status')
        batch_op.drop_column('target_scope')
