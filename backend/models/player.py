"""SQLAlchemy model for NFL players."""

from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Player(Base):
    """Represents a current or historical NFL player."""

    __tablename__ = "players"

    gsis_id: Mapped[str] = mapped_column(
        String(20),
        primary_key=True,
    )

    display_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )

    common_first_name: Mapped[Optional[str]] = mapped_column(
        String(75),
        nullable=True,
    )

    first_name: Mapped[Optional[str]] = mapped_column(
        String(75),
        nullable=True,
    )

    last_name: Mapped[Optional[str]] = mapped_column(
        String(75),
        nullable=True,
        index=True,
    )

    short_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    football_name: Mapped[Optional[str]] = mapped_column(
        String(75),
        nullable=True,
    )

    suffix: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )

    esb_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    nfl_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    pfr_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    pff_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    espn_id: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )

    birth_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )

    position_group: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
    )

    position: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        index=True,
    )

    height: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
    )

    weight: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    headshot: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    college_name: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )

    college_conference: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    jersey_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    rookie_season: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    last_season: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    latest_team: Mapped[Optional[str]] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=True,
        index=True,
    )

    status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    years_of_experience: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    draft_year: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    draft_round: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    draft_pick: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    draft_team: Mapped[Optional[str]] = mapped_column(
        ForeignKey("teams.team_abbr"),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"Player(gsis_id={self.gsis_id!r}, "
            f"display_name={self.display_name!r}, "
            f"position={self.position!r})"
        )