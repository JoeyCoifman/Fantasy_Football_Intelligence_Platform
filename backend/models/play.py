"""Database model for NFL play-by-play records."""

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Play(Base):
    """One NFL play belonging to a scheduled game."""

    __tablename__ = "plays"

    __table_args__ = (
    UniqueConstraint(
        "game_id",
        "play_id",
        name="uq_plays_game_id_play_id",
    ),
)

    play_record_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    game_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("games.game_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    play_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    season: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    week: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
    )

    quarter: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    game_clock: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    play_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        index=True,
    )

    possession_team: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        index=True,
    )

    defensive_team: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    down: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    yards_to_go: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    yardline_100: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    yards_gained: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    first_down: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    touchdown: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    passer_player_id: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    passer_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    receiver_player_id: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    receiver_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    rusher_player_id: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    rusher_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    touchdown_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    field_goal_result: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    extra_point_result: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    two_point_conversion_result: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    interception: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    interception_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    fumble_lost: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    sack: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    sack_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    penalty: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    penalty_team: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    penalty_player_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    penalty_yards: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    home_score: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    away_score: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    epa: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    wpa: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    drive_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    drive_result: Mapped[str | None] = mapped_column(
        String(80),
        nullable=True,
    )

    drive_ended_with_score: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )