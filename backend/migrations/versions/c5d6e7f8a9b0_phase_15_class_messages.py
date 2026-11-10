"""phase-15-class-messages

Revision ID: c5d6e7f8a9b0
Revises: b2c3d4e5f6a7
Create Date: 2026-11-10 08:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c5d6e7f8a9b0'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'class_messages',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('class_group_id', sa.String(length=36), nullable=False),
        sa.Column('sender_user_id', sa.String(length=36), nullable=False),
        sa.Column('sender_name', sa.String(length=200), nullable=False),
        sa.Column('sender_role', sa.String(length=20), nullable=False),
        sa.Column('sender_public_id', sa.String(length=50), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['class_group_id'], ['class_groups.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['sender_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('class_messages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_class_messages_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_class_messages_class_group_id'), ['class_group_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_class_messages_sender_user_id'), ['sender_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_class_messages_deleted_at'), ['deleted_at'], unique=False)
        batch_op.create_index('ix_class_message_class_created', ['class_group_id', 'created_at'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('class_messages', schema=None) as batch_op:
        batch_op.drop_index('ix_class_message_class_created')
        batch_op.drop_index(batch_op.f('ix_class_messages_deleted_at'))
        batch_op.drop_index(batch_op.f('ix_class_messages_sender_user_id'))
        batch_op.drop_index(batch_op.f('ix_class_messages_class_group_id'))
        batch_op.drop_index(batch_op.f('ix_class_messages_id'))
    op.drop_table('class_messages')

