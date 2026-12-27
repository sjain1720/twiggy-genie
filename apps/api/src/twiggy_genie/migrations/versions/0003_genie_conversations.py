"""Persist user-scoped Genie confirmation state.

Revision ID: 0003_genie_conversations
Revises: 0002_confirmation_budget
"""
from typing import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0003_genie_conversations"
down_revision: str | None = "0002_confirmation_budget"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "genie_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("pending_confirmation_hash", sa.String(length=64), nullable=True),
        sa.Column("pending_confirmation_stage", sa.String(length=24), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_genie_conversations_user_id", "genie_conversations", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_genie_conversations_user_id", table_name="genie_conversations")
    op.drop_table("genie_conversations")
