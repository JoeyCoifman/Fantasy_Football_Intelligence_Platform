"""SQLAlchemy model for NFL games."""

from datetime import date, time
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Game(Base):
    """Represents one scheduled or completed NFL game."""

    __tablename__ = "games"

    game_id: Mapped[str] = mapped_column(
        String(30),
        primary_key=True,
    )

    season: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    game_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    week: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    gameday: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )

    weekday: Mapped[Optional[str]] = mapped_column(
        String(15),
        nullable=True,
    )

    gametime: Mapped[Optional[time]] = mapped_column(
        Time,
        nullable=True,
    )

    away_team: Mapped[str] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=False,
        index=True,
    )

    away_score: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    home_team: Mapped[str] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=False,
        index=True,
    )

    home_score: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    location: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    result: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    total: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    overtime: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        nullable=True,
    )

    away_rest: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    home_rest: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    away_moneyline: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    home_moneyline: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    spread_line: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    away_spread_odds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    home_spread_odds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    total_line: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    under_odds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    over_odds: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    div_game: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        nullable=True,
    )

    roof: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    surface: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    temp: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    wind: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    away_qb_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    home_qb_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    away_qb_name: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    home_qb_name: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    away_coach: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    home_coach: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    referee: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    stadium_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    stadium: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"Game(game_id={self.game_id!r}, "
            f"away_team={self.away_team!r}, "
            f"home_team={self.home_team!r})"
        )