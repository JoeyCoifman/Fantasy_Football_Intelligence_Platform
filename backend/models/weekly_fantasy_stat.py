"""SQLAlchemy model for curated weekly fantasy statistics."""

from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WeeklyFantasyStat(Base):
    __tablename__ = "weekly_fantasy_stats"
    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "game_id",
            name="uq_weekly_fantasy_stats_player_game",
        ),
    )

    weekly_stat_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id"),
        nullable=False,
        index=True,
    )

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.game_id"),
        nullable=False,
        index=True,
    )

    season: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    season_type: Mapped[str] = mapped_column(String(10), nullable=False)

    team: Mapped[Optional[str]] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=True,
        index=True,
    )

    opponent_team: Mapped[Optional[str]] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=True,
    )

    position: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    attempts: Mapped[Optional[int]] = mapped_column(Integer)
    completions: Mapped[Optional[int]] = mapped_column(Integer)
    passing_yards: Mapped[Optional[float]] = mapped_column(Float)
    passing_tds: Mapped[Optional[int]] = mapped_column(Integer)
    passing_interceptions: Mapped[Optional[int]] = mapped_column(Integer)
    passing_air_yards: Mapped[Optional[float]] = mapped_column(Float)
    passing_first_downs: Mapped[Optional[int]] = mapped_column(Integer)
    passing_epa: Mapped[Optional[float]] = mapped_column(Float)
    passing_cpoe: Mapped[Optional[float]] = mapped_column(Float)

    carries: Mapped[Optional[int]] = mapped_column(Integer)
    rushing_yards: Mapped[Optional[float]] = mapped_column(Float)
    rushing_tds: Mapped[Optional[int]] = mapped_column(Integer)
    rushing_first_downs: Mapped[Optional[int]] = mapped_column(Integer)
    rushing_epa: Mapped[Optional[float]] = mapped_column(Float)

    targets: Mapped[Optional[int]] = mapped_column(Integer)
    receptions: Mapped[Optional[int]] = mapped_column(Integer)
    receiving_yards: Mapped[Optional[float]] = mapped_column(Float)
    receiving_tds: Mapped[Optional[int]] = mapped_column(Integer)
    receiving_air_yards: Mapped[Optional[float]] = mapped_column(Float)
    receiving_yards_after_catch: Mapped[Optional[float]] = mapped_column(Float)
    receiving_first_downs: Mapped[Optional[int]] = mapped_column(Integer)
    receiving_epa: Mapped[Optional[float]] = mapped_column(Float)

    kicking_fg_made: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_attempts: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_missed: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_0_19: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_20_29: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_30_39: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_40_49: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_50_59: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_fg_made_60_plus: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_xp_made: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_xp_attempts: Mapped[Optional[int]] = mapped_column(Integer)
    kicking_xp_missed: Mapped[Optional[int]] = mapped_column(Integer)

    target_share: Mapped[Optional[float]] = mapped_column(Float)
    air_yards_share: Mapped[Optional[float]] = mapped_column(Float)
    wopr: Mapped[Optional[float]] = mapped_column(Float)

    fantasy_points: Mapped[Optional[float]] = mapped_column(Float)
    fantasy_points_ppr: Mapped[Optional[float]] = mapped_column(Float)
