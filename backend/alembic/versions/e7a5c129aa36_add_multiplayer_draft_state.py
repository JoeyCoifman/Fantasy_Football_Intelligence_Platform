"""Add multiplayer draft state

Revision ID: e7a5c129aa36
Revises: d6f235ab91cc
Create Date: 2026-08-21 10:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e7a5c129aa36"
down_revision: Union[str, Sequence[str], None] = "d6f235ab91cc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "draft_sessions",
        sa.Column(
            "current_pick_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "draft_sessions",
        sa.Column(
            "paused_remaining_seconds",
            sa.Integer(),
            nullable=True,
        ),
    )
    op.add_column(
        "draft_picks",
        sa.Column(
            "fantasy_team_id",
            sa.Integer(),
            nullable=True,
        ),
    )
    op.add_column(
        "draft_picks",
        sa.Column(
            "selected_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.add_column(
        "draft_picks",
        sa.Column(
            "is_autodraft",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_foreign_key(
        "fk_draft_picks_fantasy_team_id",
        "draft_picks",
        "fantasy_teams",
        ["fantasy_team_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_draft_picks_selected_by_user_id",
        "draft_picks",
        "users",
        ["selected_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_draft_picks_fantasy_team_id",
        "draft_picks",
        ["fantasy_team_id"],
    )
    op.create_index(
        "ix_draft_picks_selected_by_user_id",
        "draft_picks",
        ["selected_by_user_id"],
    )
    op.create_index(
        "ix_draft_picks_is_autodraft",
        "draft_picks",
        ["is_autodraft"],
    )
    op.alter_column(
        "draft_picks",
        "is_autodraft",
        server_default=None,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_draft_picks_is_autodraft",
        table_name="draft_picks",
    )
    op.drop_index(
        "ix_draft_picks_selected_by_user_id",
        table_name="draft_picks",
    )
    op.drop_index(
        "ix_draft_picks_fantasy_team_id",
        table_name="draft_picks",
    )
    op.drop_constraint(
        "fk_draft_picks_selected_by_user_id",
        "draft_picks",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_draft_picks_fantasy_team_id",
        "draft_picks",
        type_="foreignkey",
    )
    op.drop_column("draft_picks", "is_autodraft")
    op.drop_column("draft_picks", "selected_by_user_id")
    op.drop_column("draft_picks", "fantasy_team_id")
    op.drop_column("draft_sessions", "paused_remaining_seconds")
    op.drop_column("draft_sessions", "current_pick_started_at")
