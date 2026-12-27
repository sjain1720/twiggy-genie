"""Bind confirmations to the effective cart budget.

Revision ID: 0002_confirmation_budget
Revises: 0001_initial_schema
"""
from typing import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002_confirmation_budget"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("order_confirmations", sa.Column("max_total", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("order_confirmations", "max_total")
