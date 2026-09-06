"""Add draft session tables

Revision ID: 4b5a7f93d2c1
Revises: 242012b292d3
Create Date: 2026-08-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4b5a7f93d2c1"
down_revision: Union[str, Sequence[str], None] = "242012b292d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "draft_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("league_id", sa.Integer(), nullable=True),
        sa.Column("fantasy_team_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("scoring_format", sa.String(length=30), nullable=False),
        sa.Column("team_count", sa.Integer(), nullable=False),
        sa.Column("round_count", sa.Integer(), nullable=False),
        sa.Column("draft_position", sa.Integer(), nullable=False),
        sa.Column("draft_type", sa.String(length=30), nullable=False),
        sa.Column("current_overall_pick", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["fantasy_team_id"],
            ["fantasy_teams.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["league_id"],
            ["fantasy_leagues.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_draft_sessions_current_overall_pick"),
        "draft_sessions",
        ["current_overall_pick"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_sessions_fantasy_team_id"),
        "draft_sessions",
        ["fantasy_team_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_sessions_league_id"),
        "draft_sessions",
        ["league_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_sessions_season"),
        "draft_sessions",
        ["season"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_sessions_status"),
        "draft_sessions",
        ["status"],
        unique=False,
    )

    op.create_table(
        "draft_picks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("draft_session_id", sa.Integer(), nullable=False),
        sa.Column("overall_pick", sa.Integer(), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("pick_in_round", sa.Integer(), nullable=False),
        sa.Column("drafting_team_position", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.String(length=30), nullable=False),
        sa.Column("is_user_pick", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["draft_session_id"],
            ["draft_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.gsis_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "draft_session_id",
            "overall_pick",
            name="uq_draft_pick_session_overall",
        ),
        sa.UniqueConstraint(
            "draft_session_id",
            "player_id",
            name="uq_draft_pick_session_player",
        ),
    )
    op.create_index(
        op.f("ix_draft_picks_draft_session_id"),
        "draft_picks",
        ["draft_session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_picks_is_user_pick"),
        "draft_picks",
        ["is_user_pick"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_picks_overall_pick"),
        "draft_picks",
        ["overall_pick"],
        unique=False,
    )
    op.create_index(
        op.f("ix_draft_picks_player_id"),
        "draft_picks",
        ["player_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_draft_picks_player_id"), table_name="draft_picks")
    op.drop_index(op.f("ix_draft_picks_overall_pick"), table_name="draft_picks")
    op.drop_index(op.f("ix_draft_picks_is_user_pick"), table_name="draft_picks")
    op.drop_index(
        op.f("ix_draft_picks_draft_session_id"),
        table_name="draft_picks",
    )
    op.drop_table("draft_picks")
    op.drop_index(op.f("ix_draft_sessions_status"), table_name="draft_sessions")
    op.drop_index(op.f("ix_draft_sessions_season"), table_name="draft_sessions")
    op.drop_index(
        op.f("ix_draft_sessions_league_id"),
        table_name="draft_sessions",
    )
    op.drop_index(
        op.f("ix_draft_sessions_fantasy_team_id"),
        table_name="draft_sessions",
    )
    op.drop_index(
        op.f("ix_draft_sessions_current_overall_pick"),
        table_name="draft_sessions",
    )
    op.drop_table("draft_sessions")
