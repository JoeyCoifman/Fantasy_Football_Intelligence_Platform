"""Database model for fantasy teams."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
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
        UniqueConstraint(
            "league_id",
            "user_id",
            name="uq_fantasy_team_league_user",
        ),
        UniqueConstraint(
            "league_id",
            "draft_position",
            name="uq_fantasy_team_league_draft_position",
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

    draft_position: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # -----------------------------------------------------------------------
    # NATIVE FANTASY IQ OWNERSHIP
    # -----------------------------------------------------------------------

    user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    # -----------------------------------------------------------------------
    # LEGACY / DISPLAY OWNERSHIP
    # -----------------------------------------------------------------------

    owner_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    favorite_nfl_team: Mapped[str | None] = mapped_column(
        String(5),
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

    def __repr__(self) -> str:
        return (
            f"FantasyTeam("
            f"id={self.id!r}, "
            f"league_id={self.league_id!r}, "
            f"name={self.name!r}, "
            f"user_id={self.user_id!r}"
            f")"
        )
