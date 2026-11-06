"""phase-10-notifications-outbox-reminders

Revision ID: f71eac47ab10
Revises: d60eabe0ebf9
Create Date: 2026-11-06 09:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f71eac47ab10'
down_revision: Union[str, Sequence[str], None] = 'd60eabe0ebf9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update notifications table
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('read_at', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('expires_at', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('related_resource', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('event_key', sa.String(length=255), nullable=True))
        batch_op.create_index('ix_notification_expires_at', ['expires_at'], unique=False)
        batch_op.create_index('ix_notification_event_key', ['event_key'], unique=False)
        batch_op.create_index('ix_notification_recipient_created', ['recipient_id', 'created_at'], unique=False)
        batch_op.create_unique_constraint('uq_notification_recipient_event_key', ['recipient_id', 'event_key'])

    # 2. Create notification_outbox table
    op.create_table(
        'notification_outbox',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('event_key', sa.String(length=255), nullable=False),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('recipient_id', sa.String(length=36), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=400), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('related_resource', sa.String(length=200), nullable=True),
        sa.Column('scheduled_for', sa.String(length=32), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='queued', nullable=False),
        sa.Column('retry_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('max_retries', sa.Integer(), server_default='3', nullable=False),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('processed_at', sa.String(length=32), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['recipient_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('event_key', name='uq_outbox_event_key'),
    )
    op.create_index('ix_outbox_event_key', 'notification_outbox', ['event_key'], unique=True)
    op.create_index('ix_outbox_event_type', 'notification_outbox', ['event_type'], unique=False)
    op.create_index('ix_outbox_recipient_id', 'notification_outbox', ['recipient_id'], unique=False)
    op.create_index('ix_outbox_category', 'notification_outbox', ['category'], unique=False)
    op.create_index('ix_outbox_scheduled_for', 'notification_outbox', ['scheduled_for'], unique=False)
    op.create_index('ix_outbox_status', 'notification_outbox', ['status'], unique=False)
    op.create_index('ix_outbox_status_scheduled', 'notification_outbox', ['status', 'scheduled_for'], unique=False)

    # 3. Create notification_preferences table
    op.create_table(
        'notification_preferences',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('timezone', sa.String(length=50), server_default='UTC', nullable=False),
        sa.Column('remind_classes', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('remind_exams', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('remind_assignments', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('remind_goals', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('email_notifications', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_notification_preferences_user_id'),
    )
    op.create_index('ix_notification_preferences_user_id', 'notification_preferences', ['user_id'], unique=True)


def downgrade() -> None:
    op.drop_table('notification_preferences')
    op.drop_table('notification_outbox')
    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.drop_constraint('uq_notification_recipient_event_key', type_='unique')
        batch_op.drop_index('ix_notification_recipient_created')
        batch_op.drop_index('ix_notification_event_key')
        batch_op.drop_index('ix_notification_expires_at')
        batch_op.drop_column('event_key')
        batch_op.drop_column('related_resource')
        batch_op.drop_column('expires_at')
        batch_op.drop_column('read_at')

