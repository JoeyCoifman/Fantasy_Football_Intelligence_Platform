"""SQLAlchemy model for NFL teams."""

from typing import Optional

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Team(Base):
    """Represents a current or historical NFL team."""

    __tablename__ = "teams"

    team_abbr: Mapped[str] = mapped_column(
        String(5),
        primary_key=True,
    )

    team_id: Mapped[Optional[str]] = mapped_column(
        String(10),
        unique=True,
        nullable=True,
    )

    team_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    team_nick: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    team_conf: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
    )

    team_division: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )

    team_color: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )

    team_color2: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )

    team_logo_espn: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    team_wordmark: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    team_logo_squared: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"Team(team_abbr={self.team_abbr!r}, "
            f"team_name={self.team_name!r})"
        )