"""Add standalone draft and simulation ownership.

Revision ID: 8af38c91d842
Revises: f4c81b2a9d10
Create Date: 2026-09-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "8af38c91d842"
down_revision: Union[str, Sequence[str], None] = "f4c81b2a9d10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "draft_sessions",
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_draft_sessions_owner_user_id",
        "draft_sessions",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_draft_sessions_owner_user_id",
        "draft_sessions",
        ["owner_user_id"],
    )
    op.add_column(
        "draft_simulations",
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_draft_simulations_owner_user_id",
        "draft_simulations",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_draft_simulations_owner_user_id",
        "draft_simulations",
        ["owner_user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_draft_simulations_owner_user_id", table_name="draft_simulations")
    op.drop_constraint(
        "fk_draft_simulations_owner_user_id",
        "draft_simulations",
        type_="foreignkey",
    )
    op.drop_column("draft_simulations", "owner_user_id")
    op.drop_index("ix_draft_sessions_owner_user_id", table_name="draft_sessions")
    op.drop_constraint(
        "fk_draft_sessions_owner_user_id", "draft_sessions", type_="foreignkey"
    )
    op.drop_column("draft_sessions", "owner_user_id")
