"""Database model for fantasy football leagues."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FantasyLeague(Base):
    """One fantasy league from Fantasy IQ or an external provider."""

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

    active_draft_session_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "draft_sessions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_fantasy_league_active_draft_session",
        ),
        nullable=True,
        index=True,
    )

    # -----------------------------------------------------------------------
    # NATIVE FANTASY IQ OWNERSHIP
    # -----------------------------------------------------------------------

    commissioner_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    # -----------------------------------------------------------------------
    # SCORING
    # -----------------------------------------------------------------------

    scoring_format: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ppr",
    )

    reception_points: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=1.0,
    )

    passing_yards_per_point: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=25.0,
    )

    passing_td_points: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=4.0,
    )

    interception_points: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=-2.0,
    )

    rushing_yards_per_point: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=10.0,
    )

    rushing_td_points: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=6.0,
    )

    receiving_yards_per_point: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=10.0,
    )

    receiving_td_points: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=6.0,
    )

    # -----------------------------------------------------------------------
    # LEAGUE SIZE
    # -----------------------------------------------------------------------

    team_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=12,
    )

    # -----------------------------------------------------------------------
    # ROSTER
    # -----------------------------------------------------------------------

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

    # -----------------------------------------------------------------------
    # DRAFT
    # -----------------------------------------------------------------------

    draft_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="snake",
    )

    draft_rounds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=15,
    )

    draft_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="unscheduled",
    )

    draft_scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    draft_pick_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=90,
    )

    draft_order_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="draft_position",
    )

    draft_order_locked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    draft_autostart: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    draft_room_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # -----------------------------------------------------------------------
    # WAIVERS
    # -----------------------------------------------------------------------

    use_faab: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    faab_budget: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    waiver_rule: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="game_time",
    )

    waiver_priority_rule: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="rolling",
    )

    waiver_clear_day: Mapped[str] = mapped_column(
        String(12),
        nullable=False,
        default="wednesday",
    )

    waiver_clear_time: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="03:00",
    )

    dropped_player_waiver_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )

    allow_zero_faab_bids: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    trade_review_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=48,
    )

    trade_deadline_week: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # -----------------------------------------------------------------------
    # PLAYOFFS
    # -----------------------------------------------------------------------

    playoff_team_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    playoff_start_week: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # -----------------------------------------------------------------------
    # STATUS
    # -----------------------------------------------------------------------

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="active",
    )

    commissioner_note: Mapped[str | None] = mapped_column(
        Text,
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
            f"FantasyLeague("
            f"id={self.id!r}, "
            f"name={self.name!r}, "
            f"season={self.season!r}, "
            f"commissioner_user_id={self.commissioner_user_id!r}"
            f")"
        )
