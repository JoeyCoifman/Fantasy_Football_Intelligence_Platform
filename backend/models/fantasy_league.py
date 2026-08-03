"""Database model for fantasy football leagues."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FantasyLeague(Base):
    """One fantasy league from a manual or external provider."""

    __tablename__ = "fantasy_leagues"

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "external_league_id",
            "season",
            name="uq_fantasy_league_provider_external_season",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    season: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    provider: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="manual",
        index=True,
    )

    external_league_id: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    scoring_format: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ppr",
    )

    team_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="active",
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