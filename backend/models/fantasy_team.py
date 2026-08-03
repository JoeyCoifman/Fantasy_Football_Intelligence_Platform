"""Database model for fantasy teams."""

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


class FantasyTeam(Base):
    """One fantasy team belonging to a fantasy league."""

    __tablename__ = "fantasy_teams"

    __table_args__ = (
        UniqueConstraint(
            "league_id",
            "external_team_id",
            name="uq_fantasy_team_league_external",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    league_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "fantasy_leagues.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    owner_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    external_team_id: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    is_user_team: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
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