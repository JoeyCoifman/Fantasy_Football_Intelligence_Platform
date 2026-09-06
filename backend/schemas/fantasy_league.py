"""Pydantic schemas for fantasy league settings."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator


ScoringFormat = Literal[
    "standard",
    "half_ppr",
    "ppr",
]

DraftType = Literal[
    "snake",
    "linear",
]

DraftStatus = Literal[
    "unscheduled",
    "scheduled",
    "live",
    "paused",
    "complete",
]

DraftOrderType = Literal[
    "draft_position",
    "custom",
    "random",
]

WaiverRule = Literal[
    "none",
    "game_time",
    "weekly",
    "continuous",
]

WaiverPriorityRule = Literal[
    "rolling",
    "reverse_standings",
    "weekly_standings",
    "faab_tiebreaker",
]

CommissionerRequestType = Literal[
    "draft",
    "settings",
    "roster",
    "waiver",
    "trade",
    "other",
]

CommissionerRequestStatus = Literal[
    "open",
    "approved",
    "declined",
    "closed",
]


class FantasyLeagueBase(BaseModel):
    """Shared fantasy league configuration."""

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    season: int = Field(
        ge=1999,
        le=2100,
    )

    provider: str = Field(
        default="manual",
        max_length=30,
    )

    external_league_id: str | None = Field(
        default=None,
        max_length=120,
    )

    scoring_format: ScoringFormat = "ppr"

    reception_points: float = Field(
        default=1.0,
        ge=0,
        le=3,
    )

    passing_yards_per_point: float = Field(
        default=25.0,
        gt=0,
    )

    passing_td_points: float = Field(
        default=4.0,
        ge=0,
        le=10,
    )

    interception_points: float = Field(
        default=-2.0,
        ge=-10,
        le=0,
    )

    rushing_yards_per_point: float = Field(
        default=10.0,
        gt=0,
    )

    rushing_td_points: float = Field(
        default=6.0,
        ge=0,
        le=10,
    )

    receiving_yards_per_point: float = Field(
        default=10.0,
        gt=0,
    )

    receiving_td_points: float = Field(
        default=6.0,
        ge=0,
        le=10,
    )

    team_count: int = Field(
        default=12,
        ge=2,
        le=32,
    )

    qb_slots: int = Field(
        default=1,
        ge=0,
        le=4,
    )

    rb_slots: int = Field(
        default=2,
        ge=0,
        le=6,
    )

    wr_slots: int = Field(
        default=2,
        ge=0,
        le=6,
    )

    te_slots: int = Field(
        default=1,
        ge=0,
        le=4,
    )

    flex_slots: int = Field(
        default=1,
        ge=0,
        le=4,
    )

    superflex_slots: int = Field(
        default=0,
        ge=0,
        le=3,
    )

    dst_slots: int = Field(
        default=1,
        ge=0,
        le=3,
    )

    bench_slots: int = Field(
        default=7,
        ge=0,
        le=20,
    )

    ir_slots: int = Field(
        default=0,
        ge=0,
        le=10,
    )

    draft_type: DraftType = "snake"

    draft_rounds: int = Field(
        default=15,
        ge=1,
        le=40,
    )

    draft_status: DraftStatus = "unscheduled"

    draft_scheduled_at: datetime | None = None

    draft_pick_seconds: int = Field(
        default=90,
        ge=10,
        le=900,
    )

    draft_order_type: DraftOrderType = "draft_position"

    draft_order_locked: bool = False

    draft_autostart: bool = False

    draft_room_note: str | None = Field(
        default=None,
        max_length=2000,
    )

    use_faab: bool = False

    faab_budget: int | None = Field(
        default=None,
        ge=0,
        le=10000,
    )

    waiver_rule: WaiverRule = "game_time"

    waiver_priority_rule: WaiverPriorityRule = "rolling"

    waiver_clear_day: str = Field(
        default="wednesday",
        max_length=12,
    )

    waiver_clear_time: str = Field(
        default="03:00",
        max_length=8,
    )

    dropped_player_waiver_days: int = Field(
        default=2,
        ge=0,
        le=7,
    )

    allow_zero_faab_bids: bool = True

    trade_review_hours: int = Field(
        default=48,
        ge=0,
        le=168,
    )

    trade_deadline_week: int | None = Field(
        default=12,
        ge=1,
        le=18,
    )

    playoff_team_count: int | None = Field(
        default=None,
        ge=2,
        le=32,
    )

    playoff_start_week: int | None = Field(
        default=None,
        ge=1,
        le=18,
    )

    status: str = Field(
        default="active",
        max_length=30,
    )

    commissioner_note: str | None = Field(
        default=None,
        max_length=4000,
    )

    @model_validator(mode="after")
    def validate_settings(
        self,
    ) -> "FantasyLeagueBase":
        """Validate dependent league settings."""

        if (
            self.use_faab
            and self.faab_budget is None
        ):
            self.faab_budget = 100

        if (
            not self.use_faab
        ):
            self.faab_budget = None

        if (
            self.playoff_team_count is not None
            and self.playoff_team_count
            > self.team_count
        ):
            raise ValueError(
                "playoff_team_count cannot exceed team_count."
            )

        return self


class FantasyLeagueCreate(
    FantasyLeagueBase
):
    """Create a fantasy league."""


class FantasyLeagueUpdate(
    BaseModel
):
    """Update fantasy league settings."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    season: int | None = Field(
        default=None,
        ge=1999,
        le=2100,
    )

    scoring_format: ScoringFormat | None = None

    reception_points: float | None = None
    passing_yards_per_point: float | None = None
    passing_td_points: float | None = None
    interception_points: float | None = None
    rushing_yards_per_point: float | None = None
    rushing_td_points: float | None = None
    receiving_yards_per_point: float | None = None
    receiving_td_points: float | None = None

    team_count: int | None = Field(
        default=None,
        ge=2,
        le=32,
    )

    qb_slots: int | None = Field(
        default=None,
        ge=0,
    )
    rb_slots: int | None = Field(
        default=None,
        ge=0,
    )
    wr_slots: int | None = Field(
        default=None,
        ge=0,
    )
    te_slots: int | None = Field(
        default=None,
        ge=0,
    )
    flex_slots: int | None = Field(
        default=None,
        ge=0,
    )
    superflex_slots: int | None = Field(
        default=None,
        ge=0,
    )
    dst_slots: int | None = Field(
        default=None,
        ge=0,
    )
    bench_slots: int | None = Field(
        default=None,
        ge=0,
    )
    ir_slots: int | None = Field(
        default=None,
        ge=0,
    )

    draft_type: DraftType | None = None

    draft_rounds: int | None = Field(
        default=None,
        ge=1,
        le=40,
    )

    draft_status: DraftStatus | None = None

    draft_scheduled_at: datetime | None = None

    draft_pick_seconds: int | None = Field(
        default=None,
        ge=10,
        le=900,
    )

    draft_order_type: DraftOrderType | None = None

    draft_order_locked: bool | None = None

    draft_autostart: bool | None = None

    draft_room_note: str | None = Field(
        default=None,
        max_length=2000,
    )

    use_faab: bool | None = None

    faab_budget: int | None = Field(
        default=None,
        ge=0,
    )

    waiver_rule: WaiverRule | None = None

    waiver_priority_rule: WaiverPriorityRule | None = None

    waiver_clear_day: str | None = Field(
        default=None,
        max_length=12,
    )

    waiver_clear_time: str | None = Field(
        default=None,
        max_length=8,
    )

    dropped_player_waiver_days: int | None = Field(
        default=None,
        ge=0,
        le=7,
    )

    allow_zero_faab_bids: bool | None = None

    trade_review_hours: int | None = Field(
        default=None,
        ge=0,
        le=168,
    )

    trade_deadline_week: int | None = Field(
        default=None,
        ge=1,
        le=18,
    )

    playoff_team_count: int | None = Field(
        default=None,
        ge=2,
    )

    playoff_start_week: int | None = Field(
        default=None,
        ge=1,
        le=18,
    )

    status: str | None = None

    commissioner_note: str | None = Field(
        default=None,
        max_length=4000,
    )


class FantasyLeagueResponse(
    FantasyLeagueBase
):
    """Fantasy league returned by the API."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
    }


class NativeFantasyLeagueResponse(
    FantasyLeagueResponse
):
    """Native authenticated league response."""

    commissioner_user_id: UUID | None = None
    current_user_role: str | None = None
    current_user_membership_status: str | None = None


class LeagueMemberResponse(BaseModel):
    """Membership row for the league members UI."""

    user_id: UUID | None
    display_name: str
    email: EmailStr | None = None
    role: str
    status: str
    team_id: int | None = None
    team_name: str | None = None
    draft_position: int | None = None


class LeagueDraftOrderItem(BaseModel):
    """One team assignment in a commissioner-managed draft order."""

    team_id: int = Field(
        ge=1,
    )
    draft_position: int = Field(
        ge=1,
        le=32,
    )


class LeagueDraftOrderUpdate(BaseModel):
    """Payload for replacing the current league draft order."""

    teams: list[LeagueDraftOrderItem] = Field(
        min_length=1,
        max_length=32,
    )

    @model_validator(mode="after")
    def validate_unique_order(self) -> "LeagueDraftOrderUpdate":
        team_ids = [
            item.team_id
            for item in self.teams
        ]
        draft_positions = [
            item.draft_position
            for item in self.teams
        ]

        if len(team_ids) != len(set(team_ids)):
            raise ValueError(
                "Draft order cannot contain duplicate teams."
            )

        if len(draft_positions) != len(set(draft_positions)):
            raise ValueError(
                "Draft order cannot contain duplicate spots."
            )

        return self


class LeagueInvitationCreate(BaseModel):
    """Create a league invitation."""

    email: EmailStr
    role: str = Field(
        default="member",
        max_length=30,
    )
    send_email: bool = True


class LeagueInvitationResponse(BaseModel):
    """League invitation returned by the API."""

    id: int
    league_id: int
    email: EmailStr
    role: str
    status: str
    expires_at: datetime
    accepted_at: datetime | None = None
    token: str | None = None
    invite_url: str | None = None
    email_delivery_status: str = "not_attempted"
    email_delivery_detail: str | None = None
    temporary_token_visible: bool = False

    model_config = {
        "from_attributes": True,
    }


class LeagueInvitationAcceptResponse(BaseModel):
    """Result of accepting a league invitation."""

    league_id: int
    membership_id: int
    role: str
    status: str
    team_id: int
    team_name: str
    draft_position: int | None = None
    favorite_nfl_team: str | None = None


class LeagueSpotResponse(BaseModel):
    """One league spot available or already claimed during invite join."""

    draft_position: int
    is_available: bool
    team_name: str | None = None


class LeagueInvitationPreviewResponse(BaseModel):
    """Public safe preview for a league invitation."""

    league_id: int
    league_name: str
    season: int
    team_count: int
    scoring_format: str
    draft_type: str
    invited_email: EmailStr
    status: str
    expires_at: datetime
    spots: list[LeagueSpotResponse] = Field(
        default_factory=list,
    )


class MyLeagueInvitationResponse(BaseModel):
    """Pending invitation visible to the authenticated invited user."""

    token: str
    league_id: int
    league_name: str
    invited_email: EmailStr
    status: str
    expires_at: datetime


class LeagueInvitationAcceptRequest(BaseModel):
    """Accept a league invitation and create the user's team."""

    team_name: str = Field(
        min_length=1,
        max_length=150,
    )
    draft_position: int | None = Field(
        default=None,
        ge=1,
        le=32,
    )
    favorite_nfl_team: str | None = Field(
        default=None,
        max_length=5,
    )


class LeagueCommissionerRequestCreate(BaseModel):
    """Create a member request for commissioner review."""

    request_type: CommissionerRequestType = "other"
    title: str = Field(
        min_length=1,
        max_length=150,
    )
    message: str = Field(
        min_length=1,
        max_length=4000,
    )


class LeagueCommissionerRequestUpdate(BaseModel):
    """Commissioner update for a member request."""

    status: CommissionerRequestStatus
    commissioner_response: str | None = Field(
        default=None,
        max_length=4000,
    )


class LeagueCommissionerRequestResponse(BaseModel):
    """Request row returned to league members or commissioners."""

    id: int
    league_id: int
    user_id: UUID
    display_name: str | None = None
    request_type: str
    title: str
    message: str
    status: str
    commissioner_response: str | None = None
    resolved_by_user_id: UUID | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LeagueDraftLaunchResponse(BaseModel):
    """Shared league draft launch or resume response."""

    league_id: int
    draft_session_id: int
    draft_status: str
    draft_pick_seconds: int
    draft_scheduled_at: datetime | None = None
    enter_url: str


class LeagueDraftStateResponse(BaseModel):
    """Current shared league draft state."""

    league_id: int
    draft_session_id: int | None = None
    draft_status: str
    draft_pick_seconds: int
    draft_scheduled_at: datetime | None = None
    enter_url: str | None = None
    current_overall_pick: int | None = None
    current_round: int | None = None
    current_pick_in_round: int | None = None
    current_draft_spot: int | None = None
    current_team_id: int | None = None
    current_team_name: str | None = None
    current_manager_name: str | None = None
