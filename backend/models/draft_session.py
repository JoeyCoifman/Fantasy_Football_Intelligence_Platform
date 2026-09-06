"""Database model for live fantasy draft sessions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DraftSession(Base):
    """One persisted live draft session."""

    __tablename__ = "draft_sessions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    owner_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    league_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "fantasy_leagues.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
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

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    season: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    scoring_format: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ppr",
    )

    team_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    round_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    draft_position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    draft_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="snake",
    )

    qb_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    rb_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )

    wr_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )

    te_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    flex_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    superflex_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    dst_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    bench_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=7,
    )

    ir_slots: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    draft_pick_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=90,
    )

    current_overall_pick: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        index=True,
    )

    current_pick_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paused_remaining_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="in_progress",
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


Index(
    "uq_active_draft_session_per_league",
    DraftSession.league_id,
    unique=True,
    postgresql_where=text("league_id IS NOT NULL AND status = 'in_progress'"),
    sqlite_where=text("league_id IS NOT NULL AND status = 'in_progress'"),
)
