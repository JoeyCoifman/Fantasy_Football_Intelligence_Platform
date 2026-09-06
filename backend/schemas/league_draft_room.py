"""Pydantic schemas for multiplayer league draft rooms."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from schemas.draft_assistant import (
    DraftBoardPlayer,
    DraftRecommendationResponse,
)


class LeagueDraftTeamResponse(BaseModel):
    """One draftable fantasy team in a league draft."""

    team_id: int
    team_name: str
    draft_position: int
    user_id: UUID | None = None
    manager_name: str | None = None


class LeagueDraftCurrentPickResponse(BaseModel):
    """Authoritative current pick metadata."""

    current_overall_pick: int
    current_round: int
    current_pick_in_round: int
    current_team_id: int | None = None
    current_team_name: str | None = None
    current_draft_spot: int | None = None
    current_user_id: UUID | None = None
    current_manager_name: str | None = None
    is_my_pick: bool = False
    is_complete: bool = False


class LeagueDraftPickResponse(BaseModel):
    """One persisted multiplayer draft pick."""

    id: int
    draft_session_id: int
    overall_pick: int
    round: int
    pick_in_round: int
    drafting_team_position: int
    fantasy_team_id: int | None = None
    fantasy_team_name: str | None = None
    selected_by_user_id: UUID | None = None
    player_id: str
    display_name: str
    position: str | None = None
    team: str | None = None
    headshot: str | None = None
    is_autodraft: bool = False
    created_at: datetime


class LeagueDraftRosterSlotResponse(BaseModel):
    """One drafted roster slot for the authenticated user's team."""

    roster_slot: str
    is_starter: bool
    player_id: str
    display_name: str
    position: str | None = None
    team: str | None = None
    headshot: str | None = None


class LeagueDraftTimerResponse(BaseModel):
    """Server-authoritative timer state."""

    pick_clock_seconds: int
    started_at: datetime | None = None
    remaining_seconds: int | None = None
    is_paused: bool = False


class LeagueDraftRoomStateResponse(BaseModel):
    """Complete multiplayer draft room state."""

    league_id: int
    league_name: str
    draft_session_id: int
    draft_status: str
    session_status: str
    draft_type: str
    team_count: int
    round_count: int
    my_team_id: int | None = None
    my_draft_position: int | None = None
    is_commissioner: bool = False
    current_pick: LeagueDraftCurrentPickResponse
    timer: LeagueDraftTimerResponse
    teams: list[LeagueDraftTeamResponse]
    picks: list[LeagueDraftPickResponse]
    recent_picks: list[LeagueDraftPickResponse]
    drafted_player_ids: list[str]
    available_players: list[DraftBoardPlayer]
    recommendation: DraftRecommendationResponse | None = None
    my_roster: list[LeagueDraftRosterSlotResponse]


class LeagueDraftDeleteResponse(BaseModel):
    """Result of deleting a shared league draft session."""

    league_id: int
    deleted_draft_session_id: int
    deleted_picks: int
    deleted_roster_rows: int
    draft_status: str
    league_status: str


class LeagueDraftPickCreate(BaseModel):
    """Normal member pick request."""

    player_id: str = Field(
        min_length=1,
        max_length=30,
    )


class LeagueDraftCommissionerPickCreate(BaseModel):
    """Commissioner override pick request."""

    player_id: str = Field(
        min_length=1,
        max_length=30,
    )
    fantasy_team_id: int | None = Field(
        default=None,
        ge=1,
    )


class LeagueDraftEventResponse(BaseModel):
    """Draft room event wrapper."""

    event: str
    state: LeagueDraftRoomStateResponse
