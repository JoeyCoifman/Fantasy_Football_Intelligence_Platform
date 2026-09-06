"""Database model for recorded fantasy draft picks."""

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
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column
from uuid import UUID

from app.database import Base


class DraftPick(Base):
    """One recorded selection in a draft session."""

    __tablename__ = "draft_picks"

    __table_args__ = (
        UniqueConstraint(
            "draft_session_id",
            "overall_pick",
            name="uq_draft_pick_session_overall",
        ),
        UniqueConstraint(
            "draft_session_id",
            "player_id",
            name="uq_draft_pick_session_player",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    draft_session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "draft_sessions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    overall_pick: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    round: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    pick_in_round: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    drafting_team_position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    fantasy_team_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "fantasy_teams.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    selected_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    player_id: Mapped[str] = mapped_column(
        String(30),
        ForeignKey(
            "players.gsis_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    is_user_pick: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    is_autodraft: Mapped[bool] = mapped_column(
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
