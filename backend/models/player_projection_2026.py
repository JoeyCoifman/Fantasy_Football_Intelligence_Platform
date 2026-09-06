"""SQLAlchemy model for 2026 fantasy football player projections."""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PlayerProjection2026(Base):
    """2026 forward-looking fantasy projection for one NFL player."""

    __tablename__ = "player_projections_2026"

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "source",
            "scoring_format",
            name="uq_player_projection_2026_player_source_scoring",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.gsis_id"),
        nullable=False,
        index=True,
    )

    season: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2026,
        index=True,
    )

    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    scoring_format: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ppr",
        index=True,
    )

    overall_rank: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    tier: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    position: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        index=True,
    )

    position_rank: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    adp: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    projected_ppg: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    previous_season_ppg: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    age: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    adp_difference: Mapped[float | None] = mapped_column(
        Float,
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

    def __repr__(self) -> str:
        return (
            f"PlayerProjection2026("
            f"player_id={self.player_id!r}, "
            f"projected_ppg={self.projected_ppg!r})"
        )