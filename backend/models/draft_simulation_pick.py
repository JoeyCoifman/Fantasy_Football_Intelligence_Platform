"""Database model for Fantasy IQ simulated draft picks."""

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
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.database import Base


class DraftSimulationPick(Base):
    """One player selected during a simulated fantasy draft."""

    __tablename__ = "draft_simulation_picks"

    __table_args__ = (
        UniqueConstraint(
            "simulation_id",
            "overall_pick",
            name="uq_draft_simulation_overall_pick",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    simulation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "draft_simulations.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    player_id: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        index=True,
    )

    fantasy_team_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    round: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    pick_in_round: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    overall_pick: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_user_pick: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )