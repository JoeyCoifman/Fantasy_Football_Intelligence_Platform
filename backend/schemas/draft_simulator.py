"""Pydantic schemas for the Fantasy IQ Draft Simulator."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


SimulationStatus = Literal[
    "active",
    "completed",
    "cancelled",
]

DraftPickSource = Literal[
    "user",
    "cpu",
]


class DraftSimulationCreate(BaseModel):
    """Create a new simulated fantasy draft."""

    league_id: int = Field(
        ge=1,
    )

    user_team_id: int | None = Field(
        default=None,
        ge=1,
    )

    name: str = Field(
        default="Mock Draft",
        min_length=1,
        max_length=150,
    )

    season: int = Field(
        default=2026,
        ge=1999,
        le=2100,
    )

    draft_position: int = Field(
        ge=1,
        le=32,
    )


class DraftSimulationPickCreate(BaseModel):
    """Record one player selected in a simulated draft."""

    player_id: str = Field(
        min_length=1,
        max_length=120,
    )

    fantasy_team_number: int = Field(
        ge=1,
        le=32,
    )

    round: int = Field(
        ge=1,
        le=40,
    )

    pick_in_round: int = Field(
        ge=1,
        le=32,
    )

    overall_pick: int = Field(
        ge=1,
        le=2000,
    )

    is_user_pick: bool = False


class DraftSimulationUserPickRequest(BaseModel):
    """User selection made while the simulator is paused."""

    player_id: str = Field(
        min_length=1,
        max_length=120,
    )


class DraftSimulationAdvanceRequest(BaseModel):
    """
    Advance the simulation until the next user pick.

    max_cpu_picks acts as a safety limit so one request cannot accidentally
    simulate an unexpectedly large number of picks.
    """

    max_cpu_picks: int = Field(
        default=100,
        ge=1,
        le=500,
    )


class DraftSimulationPickResponse(BaseModel):
    """One completed pick from the simulated draft."""

    id: int

    simulation_id: int

    player_id: str

    display_name: str | None = None

    position: str | None = None

    nfl_team: str | None = None

    bye_week: int | None = None

    fantasy_team_number: int

    round: int

    pick_in_round: int

    overall_pick: int

    is_user_pick: bool

    pick_source: DraftPickSource

    created_at: datetime

    model_config = {
        "from_attributes": True,
    }


class DraftSimulationTeamRosterPlayer(BaseModel):
    """One player currently assigned to a simulated fantasy team."""

    player_id: str

    display_name: str

    position: str | None = None

    nfl_team: str | None = None

    bye_week: int | None = None

    round: int = Field(
        ge=1,
    )

    overall_pick: int = Field(
        ge=1,
    )


class DraftSimulationTeamState(BaseModel):
    """Current roster state for one team in the simulated draft."""

    fantasy_team_number: int = Field(
        ge=1,
    )

    is_user_team: bool = False

    total_players: int = Field(
        ge=0,
    )

    position_counts: dict[str, int] = Field(
        default_factory=dict,
    )

    players: list[
        DraftSimulationTeamRosterPlayer
    ] = Field(
        default_factory=list,
    )


class DraftSimulationLeagueContext(BaseModel):
    """League configuration used by the simulation."""

    league_id: int

    league_name: str

    season: int

    scoring_format: str

    team_count: int = Field(
        ge=2,
    )

    qb_slots: int = Field(
        ge=0,
    )

    rb_slots: int = Field(
        ge=0,
    )

    wr_slots: int = Field(
        ge=0,
    )

    te_slots: int = Field(
        ge=0,
    )

    flex_slots: int = Field(
        ge=0,
    )

    superflex_slots: int = Field(
        ge=0,
    )

    dst_slots: int = Field(
        ge=0,
    )

    bench_slots: int = Field(
        ge=0,
    )

    ir_slots: int = Field(
        ge=0,
    )

    draft_type: str

    draft_rounds: int = Field(
        ge=1,
    )


class DraftSimulationTurnState(BaseModel):
    """Current draft turn information."""

    round: int = Field(
        ge=1,
    )

    pick_in_round: int = Field(
        ge=1,
    )

    overall_pick: int = Field(
        ge=1,
    )

    fantasy_team_number: int = Field(
        ge=1,
    )

    is_user_turn: bool

    draft_direction: Literal[
        "forward",
        "reverse",
    ]


class DraftSimulationProgress(BaseModel):
    """Overall progress through the simulated draft."""

    completed_picks: int = Field(
        ge=0,
    )

    total_picks: int = Field(
        ge=1,
    )

    remaining_picks: int = Field(
        ge=0,
    )

    completion_percentage: float = Field(
        ge=0,
        le=100,
    )


class DraftSimulationCPUDecision(BaseModel):
    """
    Debug information explaining one CPU selection.

    This allows us to inspect the simulator later without exposing
    implementation details directly to the main draft UI.
    """

    fantasy_team_number: int

    selected_player_id: str

    selected_player_name: str | None = None

    position: str | None = None

    base_draft_score: float

    roster_need_adjustment: float = 0.0

    random_variation: float = 0.0

    final_simulation_score: float

    reason: str


class DraftSimulationStateResponse(BaseModel):
    """Complete current state of one simulated fantasy draft."""

    id: int

    league_id: int

    user_team_id: int | None = None

    name: str

    season: int

    draft_position: int

    current_round: int

    current_pick: int

    overall_pick: int

    status: SimulationStatus

    created_at: datetime

    updated_at: datetime

    league: DraftSimulationLeagueContext

    current_turn: DraftSimulationTurnState | None

    progress: DraftSimulationProgress

    picks: list[
        DraftSimulationPickResponse
    ] = Field(
        default_factory=list,
    )

    teams: list[
        DraftSimulationTeamState
    ] = Field(
        default_factory=list,
    )

    user_team: DraftSimulationTeamState | None = None

    drafted_player_ids: list[str] = Field(
        default_factory=list,
    )

    model_config = {
        "from_attributes": True,
    }


class DraftSimulationCreateResponse(BaseModel):
    """Response returned after creating a new simulation."""

    simulation: DraftSimulationStateResponse

    message: str = (
        "Draft simulation created successfully."
    )


class DraftSimulationAdvanceResponse(BaseModel):
    """
    State returned after automatically advancing CPU selections.

    The simulator should stop as soon as it reaches the user's turn or
    the draft finishes.
    """

    simulation: DraftSimulationStateResponse

    cpu_picks_made: int = Field(
        ge=0,
    )

    cpu_decisions: list[
        DraftSimulationCPUDecision
    ] = Field(
        default_factory=list,
    )

    reached_user_turn: bool

    draft_completed: bool


class DraftSimulationUserPickResponse(BaseModel):
    """Response returned after the user selects a player."""

    simulation: DraftSimulationStateResponse

    pick: DraftSimulationPickResponse

    message: str = (
        "Player drafted successfully."
    )


class DraftSimulationRecommendationResponse(BaseModel):
    """
    Draft Assistant recommendation for the user's current simulator turn.

    recommendation intentionally remains dictionary-shaped here so the
    simulator can expose the existing Draft Assistant response without
    duplicating that complete schema.
    """

    simulation_id: int

    is_user_turn: bool

    recommendation: dict | None = None

    message: str | None = None


class DraftSimulationSummary(BaseModel):
    """Compact completed-draft summary."""

    simulation_id: int

    name: str

    league_id: int

    season: int

    draft_position: int

    status: SimulationStatus

    total_picks: int

    user_pick_count: int

    user_roster: DraftSimulationTeamState | None = None

    created_at: datetime

    updated_at: datetime
