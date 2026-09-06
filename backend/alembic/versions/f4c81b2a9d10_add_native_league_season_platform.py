"""Add native league season platform

Revision ID: f4c81b2a9d10
Revises: 26a4f8d91bb7
Create Date: 2026-08-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f4c81b2a9d10"
down_revision: Union[str, Sequence[str], None] = "26a4f8d91bb7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "fantasy_leagues",
        sa.Column("active_draft_session_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_fantasy_league_active_draft_session",
        "fantasy_leagues",
        "draft_sessions",
        ["active_draft_session_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_fantasy_leagues_active_draft_session_id",
        "fantasy_leagues",
        ["active_draft_session_id"],
    )
    op.add_column(
        "fantasy_leagues",
        sa.Column("trade_deadline_week", sa.Integer(), nullable=True),
    )

    # Preserve the newest unfinished room as authoritative and retire any
    # duplicate stale rooms before applying the partial uniqueness guard.
    op.execute(
        """
        UPDATE draft_sessions
        SET status = 'complete'
        WHERE league_id IS NOT NULL
          AND status = 'in_progress'
          AND id NOT IN (
              SELECT MAX(id)
              FROM draft_sessions
              WHERE league_id IS NOT NULL AND status = 'in_progress'
              GROUP BY league_id
          )
        """
    )
    op.execute(
        """
        UPDATE fantasy_leagues AS league
        SET active_draft_session_id = current_room.id
        FROM (
            SELECT league_id, MAX(id) AS id
            FROM draft_sessions
            WHERE league_id IS NOT NULL AND status = 'in_progress'
            GROUP BY league_id
        ) AS current_room
        WHERE league.id = current_room.league_id
        """
    )
    op.create_index(
        "uq_active_draft_session_per_league",
        "draft_sessions",
        ["league_id"],
        unique=True,
        postgresql_where=sa.text(
            "league_id IS NOT NULL AND status = 'in_progress'"
        ),
    )

    op.add_column(
        "fantasy_roster_players",
        sa.Column("league_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_fantasy_roster_players_league_id",
        "fantasy_roster_players",
        "fantasy_leagues",
        ["league_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_fantasy_roster_players_league_id",
        "fantasy_roster_players",
        ["league_id"],
    )
    op.execute(
        """
        UPDATE fantasy_roster_players AS roster
        SET league_id = team.league_id
        FROM fantasy_teams AS team
        JOIN fantasy_leagues AS league ON league.id = team.league_id
        WHERE team.id = roster.fantasy_team_id
          AND league.provider = 'fantasy_iq'
        """
    )
    op.create_unique_constraint(
        "uq_fantasy_roster_league_player",
        "fantasy_roster_players",
        ["league_id", "player_id"],
    )

    op.create_table(
        "league_seasons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("current_week", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="preseason"),
        sa.Column("schedule_generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("playoff_seeded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("champion_team_id", sa.Integer(), nullable=True),
        sa.Column("runner_up_team_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["champion_team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["runner_up_team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("league_id", "season", name="uq_league_season"),
    )
    op.create_index("ix_league_seasons_league_id", "league_seasons", ["league_id"])
    op.create_index("ix_league_seasons_season", "league_seasons", ["season"])
    op.create_index("ix_league_seasons_status", "league_seasons", ["status"])

    op.create_table(
        "fantasy_team_seasons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("faab_remaining", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("waiver_priority", sa.Integer(), nullable=False),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ties", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("points_for", sa.Float(), nullable=False, server_default="0"),
        sa.Column("points_against", sa.Float(), nullable=False, server_default="0"),
        sa.Column("playoff_seed", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("league_id", "season", "team_id", name="uq_fantasy_team_season"),
        sa.UniqueConstraint("league_id", "season", "waiver_priority", name="uq_fantasy_team_season_waiver_priority"),
    )
    for column in ("league_id", "season", "team_id"):
        op.create_index(f"ix_fantasy_team_seasons_{column}", "fantasy_team_seasons", [column])

    op.create_table(
        "fantasy_lineup_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("week", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.String(length=20), nullable=False),
        sa.Column("slot", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.gsis_id"], ondelete="CASCADE"),
        sa.UniqueConstraint("team_id", "season", "week", "player_id", name="uq_lineup_team_week_player"),
        sa.UniqueConstraint("team_id", "season", "week", "slot", name="uq_lineup_team_week_slot"),
    )
    for column in ("league_id", "team_id", "season", "week", "player_id"):
        op.create_index(f"ix_fantasy_lineup_entries_{column}", "fantasy_lineup_entries", [column])

    op.create_table(
        "league_matchups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("week", sa.Integer(), nullable=False),
        sa.Column("matchup_type", sa.String(length=24), nullable=False, server_default="regular"),
        sa.Column("playoff_round", sa.String(length=24), nullable=True),
        sa.Column("bracket_position", sa.Integer(), nullable=True),
        sa.Column("team_a_id", sa.Integer(), nullable=False),
        sa.Column("team_b_id", sa.Integer(), nullable=False),
        sa.Column("team_a_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("team_b_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="scheduled"),
        sa.Column("winner_team_id", sa.Integer(), nullable=True),
        sa.Column("is_tie", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_a_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_b_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["winner_team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("league_id", "season", "week", "team_a_id", name="uq_matchup_team_a_week"),
        sa.UniqueConstraint("league_id", "season", "week", "team_b_id", name="uq_matchup_team_b_week"),
    )
    for column in ("league_id", "season", "week", "status"):
        op.create_index(f"ix_league_matchups_{column}", "league_matchups", [column])

    op.create_table(
        "league_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("secondary_team_id", sa.Integer(), nullable=True),
        sa.Column("transaction_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="complete"),
        sa.Column("player_id", sa.String(length=20), nullable=True),
        sa.Column("related_player_id", sa.String(length=20), nullable=True),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["secondary_team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["player_id"], ["players.gsis_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["related_player_id"], ["players.gsis_id"], ondelete="SET NULL"),
    )
    for column in ("league_id", "actor_user_id", "transaction_type", "created_at"):
        op.create_index(f"ix_league_transactions_{column}", "league_transactions", [column])

    op.create_table(
        "player_waiver_statuses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.String(length=20), nullable=False),
        sa.Column("dropped_by_team_id", sa.Integer(), nullable=True),
        sa.Column("clears_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.gsis_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dropped_by_team_id"], ["fantasy_teams.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("league_id", "player_id", name="uq_player_league_waiver"),
    )
    for column in ("league_id", "player_id", "clears_at"):
        op.create_index(f"ix_player_waiver_statuses_{column}", "player_waiver_statuses", [column])

    op.create_table(
        "waiver_claims",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("player_id", sa.String(length=20), nullable=False),
        sa.Column("drop_player_id", sa.String(length=20), nullable=True),
        sa.Column("bid_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("priority_at_submit", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("process_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("failure_reason", sa.String(length=250), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.gsis_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["drop_player_id"], ["players.gsis_id"], ondelete="SET NULL"),
    )
    for column in ("league_id", "team_id", "player_id", "status", "process_at", "created_at"):
        op.create_index(f"ix_waiver_claims_{column}", "waiver_claims", [column])

    op.create_table(
        "league_trades",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("proposer_team_id", sa.Integer(), nullable=False),
        sa.Column("recipient_team_id", sa.Integer(), nullable=False),
        sa.Column("proposed_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proposer_team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recipient_team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proposed_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
    )
    for column in ("league_id", "status", "created_at"):
        op.create_index(f"ix_league_trades_{column}", "league_trades", [column])

    op.create_table(
        "league_trade_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trade_id", sa.Integer(), nullable=False),
        sa.Column("from_team_id", sa.Integer(), nullable=False),
        sa.Column("to_team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(["trade_id"], ["league_trades.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["from_team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_team_id"], ["fantasy_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.gsis_id"], ondelete="CASCADE"),
        sa.UniqueConstraint("trade_id", "player_id", name="uq_trade_player"),
    )
    op.create_index("ix_league_trade_assets_trade_id", "league_trade_assets", ["trade_id"])

    op.create_table(
        "league_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("league_id", sa.Integer(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("related_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["league_id"], ["fantasy_leagues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    for column in ("league_id", "user_id", "created_at"):
        op.create_index(f"ix_league_notifications_{column}", "league_notifications", [column])


def downgrade() -> None:
    for table in (
        "league_notifications",
        "league_trade_assets",
        "league_trades",
        "waiver_claims",
        "player_waiver_statuses",
        "league_transactions",
        "league_matchups",
        "fantasy_lineup_entries",
        "fantasy_team_seasons",
        "league_seasons",
    ):
        op.drop_table(table)

    op.drop_constraint(
        "uq_fantasy_roster_league_player",
        "fantasy_roster_players",
        type_="unique",
    )
    op.drop_index(
        "ix_fantasy_roster_players_league_id",
        table_name="fantasy_roster_players",
    )
    op.drop_constraint(
        "fk_fantasy_roster_players_league_id",
        "fantasy_roster_players",
        type_="foreignkey",
    )
    op.drop_column("fantasy_roster_players", "league_id")
    op.drop_index(
        "uq_active_draft_session_per_league", table_name="draft_sessions"
    )
    op.drop_column("fantasy_leagues", "trade_deadline_week")
    op.drop_index(
        "ix_fantasy_leagues_active_draft_session_id",
        table_name="fantasy_leagues",
    )
    op.drop_constraint(
        "fk_fantasy_league_active_draft_session",
        "fantasy_leagues",
        type_="foreignkey",
    )
    op.drop_column("fantasy_leagues", "active_draft_session_id")
