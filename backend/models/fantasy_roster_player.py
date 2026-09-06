"""Database model connecting NFL players to fantasy teams."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FantasyRosterPlayer(Base):
    """One NFL player assigned to one fantasy roster."""

    __tablename__ = "fantasy_roster_players"

    __table_args__ = (
        UniqueConstraint(
            "league_id",
            "player_id",
            name="uq_fantasy_roster_league_player",
        ),
        UniqueConstraint(
            "fantasy_team_id",
            "player_id",
            name="uq_fantasy_roster_team_player",
        ),
        UniqueConstraint(
            "fantasy_team_id",
            "roster_slot",
            name="uq_fantasy_roster_team_slot",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    fantasy_team_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "fantasy_teams.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    player_id: Mapped[str] = mapped_column(
        String(30),
        ForeignKey(
            "players.gsis_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    roster_slot: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    is_starter: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    acquired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    league_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "fantasy_leagues.id",
            ondelete="CASCADE",
        ),
        nullable=True,
        index=True,
    )
