"""Durable native-league season, lineup, and transaction models."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class LeagueSeason(Base):
    """Authoritative lifecycle state for one league season."""

    __tablename__ = "league_seasons"
    __table_args__ = (
        UniqueConstraint(
            "league_id", "season", name="uq_league_season"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    season: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    current_week: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="preseason", index=True
    )
    schedule_generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    playoff_seeded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    champion_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    runner_up_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now()
    )


class FantasyTeamSeason(Base):
    """Record, budget, priority, and playoff seed for one fantasy team."""

    __tablename__ = "fantasy_team_seasons"
    __table_args__ = (
        UniqueConstraint(
            "league_id", "season", "team_id",
            name="uq_fantasy_team_season",
        ),
        UniqueConstraint(
            "league_id", "season", "waiver_priority",
            name="uq_fantasy_team_season_waiver_priority",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    season: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    faab_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    waiver_priority: Mapped[int] = mapped_column(Integer, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    losses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ties: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points_for: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    points_against: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    playoff_seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now()
    )


class FantasyLineupEntry(Base):
    """One player assignment in an immutable-by-week lineup snapshot."""

    __tablename__ = "fantasy_lineup_entries"
    __table_args__ = (
        UniqueConstraint(
            "team_id", "season", "week", "player_id",
            name="uq_lineup_team_week_player",
        ),
        UniqueConstraint(
            "team_id", "season", "week", "slot",
            name="uq_lineup_team_week_slot",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    season: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slot: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now()
    )


class LeagueMatchup(Base):
    """One persisted regular-season or playoff fantasy matchup."""

    __tablename__ = "league_matchups"
    __table_args__ = (
        UniqueConstraint(
            "league_id", "season", "week", "team_a_id",
            name="uq_matchup_team_a_week",
        ),
        UniqueConstraint(
            "league_id", "season", "week", "team_b_id",
            name="uq_matchup_team_b_week",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    season: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    matchup_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="regular"
    )
    playoff_round: Mapped[str | None] = mapped_column(String(24), nullable=True)
    bracket_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_a_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    team_b_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    team_a_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    team_b_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="scheduled", index=True
    )
    winner_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    is_tie: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now()
    )


class LeagueTransaction(Base):
    """League activity and commissioner audit ledger."""

    __tablename__ = "league_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True, index=True
    )
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    secondary_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    transaction_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="complete")
    player_id: Mapped[str | None] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="SET NULL"), nullable=True
    )
    related_player_id: Mapped[str | None] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="SET NULL"), nullable=True
    )
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class PlayerWaiverStatus(Base):
    """League-specific waiver availability for a dropped player."""

    __tablename__ = "player_waiver_statuses"
    __table_args__ = (
        UniqueConstraint("league_id", "player_id", name="uq_player_league_waiver"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="CASCADE"), nullable=False, index=True
    )
    dropped_by_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="SET NULL"), nullable=True
    )
    clears_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class WaiverClaim(Base):
    """One pending or processed waiver claim."""

    __tablename__ = "waiver_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="CASCADE"), nullable=False, index=True
    )
    drop_player_id: Mapped[str | None] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="SET NULL"), nullable=True
    )
    bid_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_at_submit: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    process_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(250), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class LeagueTrade(Base):
    """Lifecycle record for an actual multi-player league trade."""

    __tablename__ = "league_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposer_team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    recipient_team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    proposed_by_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class LeagueTradeAsset(Base):
    """A player whose ownership is exchanged by a trade."""

    __tablename__ = "league_trade_assets"
    __table_args__ = (
        UniqueConstraint("trade_id", "player_id", name="uq_trade_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trade_id: Mapped[int] = mapped_column(
        ForeignKey("league_trades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    to_team_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_teams.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id", ondelete="CASCADE"), nullable=False
    )


class LeagueNotification(Base):
    """Lightweight in-app league notification."""

    __tablename__ = "league_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    league_id: Mapped[int] = mapped_column(
        ForeignKey("fantasy_leagues.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    related_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
