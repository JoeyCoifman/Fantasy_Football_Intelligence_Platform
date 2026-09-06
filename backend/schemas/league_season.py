"""API contracts for native league season operations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LineupAssignment(BaseModel):
    player_id: str = Field(min_length=1, max_length=30)
    slot: str = Field(min_length=2, max_length=24)


class LineupUpdate(BaseModel):
    assignments: list[LineupAssignment]


class LineupPlayerResponse(BaseModel):
    player_id: str
    display_name: str
    position: str | None = None
    nfl_team: str | None = None
    headshot: str | None = None
    slot: str
    is_starter: bool
    is_locked: bool
    fantasy_points: float


class LineupResponse(BaseModel):
    league_id: int
    team_id: int
    team_name: str
    season: int
    week: int
    players: list[LineupPlayerResponse]
    starter_points: float
    is_final: bool


class RosterTransactionCreate(BaseModel):
    add_player_id: str | None = Field(default=None, max_length=30)
    drop_player_id: str | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def require_action(self) -> "RosterTransactionCreate":
        if not self.add_player_id and not self.drop_player_id:
            raise ValueError("An add or drop player is required.")
        if self.add_player_id == self.drop_player_id:
            raise ValueError("The add and drop player must be different.")
        return self


class RosterTransactionResponse(BaseModel):
    league_id: int
    team_id: int
    added_player_id: str | None = None
    dropped_player_id: str | None = None
    transaction_id: int
    message: str


class WaiverClaimCreate(BaseModel):
    player_id: str = Field(min_length=1, max_length=30)
    drop_player_id: str | None = Field(default=None, max_length=30)
    bid_amount: int = Field(default=0, ge=0)


class WaiverClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    league_id: int
    team_id: int
    user_id: UUID
    player_id: str
    player_display_name: str | None = None
    player_position: str | None = None
    player_headshot: str | None = None
    drop_player_id: str | None
    drop_player_display_name: str | None = None
    bid_amount: int
    priority_at_submit: int
    status: str
    process_at: datetime
    failure_reason: str | None
    processed_at: datetime | None
    created_at: datetime


class WaiverProcessResponse(BaseModel):
    league_id: int
    processed_claims: int
    successful_claims: int
    failed_claims: int


class TradeCreate(BaseModel):
    recipient_team_id: int
    offered_player_ids: list[str] = Field(min_length=1, max_length=12)
    requested_player_ids: list[str] = Field(min_length=1, max_length=12)
    message: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_unique_assets(self) -> "TradeCreate":
        all_players = self.offered_player_ids + self.requested_player_ids
        if len(all_players) != len(set(all_players)):
            raise ValueError("A player can appear only once in a trade.")
        return self


class TradeAssetResponse(BaseModel):
    player_id: str
    display_name: str
    position: str | None
    from_team_id: int
    to_team_id: int


class TradeResponse(BaseModel):
    id: int
    league_id: int
    proposer_team_id: int
    proposer_team_name: str
    recipient_team_id: int
    recipient_team_name: str
    proposed_by_user_id: UUID
    status: str
    message: str | None
    accepted_at: datetime | None
    review_expires_at: datetime | None
    resolved_by_user_id: UUID | None
    resolved_at: datetime | None
    created_at: datetime
    assets: list[TradeAssetResponse]


class MatchupLineupPlayer(BaseModel):
    player_id: str
    display_name: str
    position: str | None
    nfl_team: str | None
    slot: str
    fantasy_points: float


class MatchupTeamResponse(BaseModel):
    team_id: int
    team_name: str
    manager_name: str | None
    score: float
    lineup: list[MatchupLineupPlayer]


class MatchupResponse(BaseModel):
    id: int
    league_id: int
    season: int
    week: int
    matchup_type: str
    playoff_round: str | None
    status: str
    team_a: MatchupTeamResponse
    team_b: MatchupTeamResponse
    winner_team_id: int | None
    is_tie: bool
    finalized_at: datetime | None


class ScheduleResponse(BaseModel):
    league_id: int
    season: int
    regular_season_weeks: int
    matchups_created: int
    generated_at: datetime


class StandingResponse(BaseModel):
    rank: int
    team_id: int
    team_name: str
    manager_name: str | None
    wins: int
    losses: int
    ties: int
    points_for: float
    points_against: float
    winning_percentage: float
    waiver_priority: int
    faab_remaining: int
    playoff_seed: int | None


class WeekFinalizeResponse(BaseModel):
    league_id: int
    season: int
    week: int
    finalized_matchups: int
    already_finalized_matchups: int


class PlayoffResponse(BaseModel):
    league_id: int
    season: int
    status: str
    playoff_team_count: int
    seeded_at: datetime | None
    champion_team_id: int | None
    runner_up_team_id: int | None
    matchups: list[MatchupResponse]


class ActivityResponse(BaseModel):
    id: int
    transaction_type: str
    status: str
    team_id: int | None
    secondary_team_id: int | None
    player_id: str | None
    related_player_id: str | None
    summary: str
    details: dict
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    league_id: int
    user_id: UUID
    notification_type: str
    title: str
    message: str
    is_read: bool
    related_id: int | None
    created_at: datetime


class PlayerAvailabilityResponse(BaseModel):
    player_id: str
    display_name: str
    position: str | None
    nfl_team: str | None
    headshot: str | None
    availability: str
    fantasy_team_id: int | None
    fantasy_team_name: str | None
    waivers_until: datetime | None
    can_add: bool
    can_claim: bool


class LeagueCalendarResponse(BaseModel):
    league_id: int
    season: int
    current_week: int
    season_status: str
    draft_date: datetime | None
    regular_season_end_week: int
    waiver_clear_day: str
    waiver_clear_time: str
    trade_deadline_week: int | None
    playoff_start_week: int
    championship_week: int


class LeagueOverviewResponse(BaseModel):
    league_id: int
    current_week: int
    season_status: str
    current_matchup: MatchupResponse | None
    standings: list[StandingResponse]
    recent_activity: list[ActivityResponse]
    pending_waiver_claims: int
    pending_trades: int
    unread_notifications: int
    champion_team_id: int | None
