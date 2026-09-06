"""Pydantic schemas for the Fantasy IQ Draft Assistant."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas.ai_advisor import AIAdvisorResponse


ScoringFormat = Literal[
    "standard",
    "half_ppr",
    "ppr",
]

DraftType = Literal[
    "snake",
    "linear",
]

DraftSessionStatus = Literal[
    "in_progress",
    "complete",
]

RecommendationTypeCode = Literal[
    "BEST_OVERALL_VALUE",
    "BIGGEST_TEAM_NEED",
    "POSITIONAL_SCARCITY",
    "SAFE_VALUE",
    "BALANCED_PICK",
]

RecommendationSource = Literal[
    "algorithm",
    "ai_override",
]

SupportedDraftPosition = Literal[
    "QB",
    "RB",
    "WR",
    "TE",
    "DST",
    "K",
]


class PositionNeed(BaseModel):
    """Roster-need information for one fantasy position."""

    position: SupportedDraftPosition

    required_starters: int = Field(
        ge=0,
        description=(
            "Number of starting lineup spots normally required "
            "at this position."
        ),
    )

    current_starters: int = Field(
        ge=0,
        description=(
            "Number of current starters occupying this position."
        ),
    )

    current_total: int = Field(
        ge=0,
        description=(
            "Total number of rostered players at this position."
        ),
    )

    open_starter_slots: int = Field(
        ge=0,
        description=(
            "Number of starting lineup spots still unfilled."
        ),
    )

    need_score: float = Field(
        ge=0,
        description=(
            "Weighted roster-need score. RB and WR receive the "
            "highest standard-league priority."
        ),
    )


class DraftBoardPlayer(BaseModel):
    """One ranked player on the draft board."""

    rank: int = Field(
        ge=1,
    )

    player_id: str = Field(
        min_length=1,
    )

    display_name: str = Field(
        min_length=1,
    )

    headshot: str | None = None
    position: SupportedDraftPosition | None = None
    team: str | None = None
    bye_week: int | None = None

    games_played: int = Field(
        ge=0,
    )

    fantasy_points_per_game: float = Field(
        ge=0,
    )

    replacement_level: float = Field(
        ge=0,
        description=(
            "Fantasy points per game available near the positional "
            "replacement cutoff."
        ),
    )

    value_over_replacement: float = Field(
        description=(
            "Player fantasy points per game minus positional "
            "replacement level."
        ),
    )

    reliability_multiplier: float = Field(
        gt=0,
        description=(
            "Sample-size adjustment based on games played."
        ),
    )

    workload_bonus: float = Field(
        ge=0,
        description=(
            "Bonus based on repeatable position-specific opportunity."
        ),
    )

    elite_player_premium: float = Field(
        ge=0,
        description=(
            "Additional value for an unusually large advantage "
            "over positional replacement."
        ),
    )

    base_draft_value: float = Field(
        ge=0,
        description=(
            "Player value before roster need and draft-context "
            "adjustments."
        ),
    )

    roster_need_bonus: float = Field(
        ge=0,
        description=(
            "Bonus based on the current fantasy roster's positional needs."
        ),
    )

    positional_scarcity_bonus: float = Field(
        ge=0,
        default=0,
        description=(
            "Bonus when the remaining player pool has limited depth "
            "at this position."
        ),
    )

    positional_overload_penalty: float = Field(
        ge=0,
        description=(
            "Penalty when the roster already contains excessive depth "
            "at this position or lacks enough core coverage for DST/K."
        ),
    )

    round_strategy_adjustment: float = Field(
        default=0,
        description=(
            "Positive or negative adjustment based on draft round. "
            "This can reduce early QB and TE recommendations."
        ),
    )

    draft_score: float = Field(
        ge=0,
        description=(
            "Final score used to rank and recommend available players."
        ),
    )

    projected_ppg: float | None = Field(
        default=None,
        ge=0,
        description=(
            "Forward-looking projected PPR points per game when an "
            "approved projection source is available."
        ),
    )

    projection_available: bool = Field(
        default=False,
        description=(
            "Whether forward-looking projection data was used for "
            "this player's draft valuation."
        ),
    )

    projection_source: str | None = None

    historical_ppg: float | None = Field(
        default=None,
        description=(
            "Historical fantasy points per game kept as separate "
            "context from projected PPG."
        ),
    )

    previous_season_ppg: float | None = Field(
        default=None,
    )

    value_source: str = Field(
        default="historical",
        description=(
            "Source used for the player's expected fantasy value."
        ),
    )

    overall_rank: int | None = Field(
        default=None,
        ge=1,
    )

    tier: int | None = Field(
        default=None,
        ge=1,
    )

    position_rank: str | None = None

    adp: float | None = Field(
        default=None,
        ge=0,
    )

    adp_difference: float | None = None

    explanation: str = Field(
        min_length=1,
    )


class DraftBoardResponse(BaseModel):
    """Ranked draft board for the selected settings."""

    season: int = Field(
        ge=1999,
        le=2100,
    )

    scoring_format: ScoringFormat

    total_players: int = Field(
        ge=0,
    )

    replacement_levels: dict[
        SupportedDraftPosition,
        float,
    ]

    players: list[DraftBoardPlayer]


class DraftRecommendationType(BaseModel):
    """Deterministic recommendation category for UI display."""

    code: RecommendationTypeCode
    label: str = Field(
        min_length=1,
    )


class DraftRecommendationScoreBreakdown(BaseModel):
    """Top-level score components for the recommended player."""

    player_value: float = Field(ge=0)
    roster_need_bonus: float = Field(ge=0)
    positional_scarcity_bonus: float = Field(ge=0)
    round_strategy_adjustment: float
    positional_overload_penalty: float = Field(ge=0)
    final_draft_score: float = Field(ge=0)


class DraftRecommendationTeamContext(BaseModel):
    """Current roster context used to explain a recommendation."""

    roster_counts: dict[
        SupportedDraftPosition,
        int,
    ]
    strongest_position: SupportedDraftPosition | None = None
    weakest_position: SupportedDraftPosition | None = None
    biggest_need: SupportedDraftPosition | None = None
    starter_completion: str
    bench_depth_label: str
    open_starter_slots: int = Field(ge=0)
    estimated_team_points: float = Field(ge=0)


class DraftNextBestComparison(BaseModel):
    """Deterministic comparison against the next-ranked alternative."""

    recommended_player_name: str = Field(min_length=1)
    alternative_player_name: str | None = None
    recommended_player_value: float = Field(ge=0)
    alternative_player_value: float | None = None
    recommended_roster_need_bonus: float = Field(ge=0)
    alternative_roster_need_bonus: float | None = None
    recommended_scarcity_bonus: float = Field(ge=0)
    alternative_scarcity_bonus: float | None = None
    recommended_overload_penalty: float = Field(ge=0)
    alternative_overload_penalty: float | None = None
    recommended_final_score: float = Field(ge=0)
    alternative_final_score: float | None = None
    explanation: str = Field(min_length=1)


class DraftRecommendationRequest(BaseModel):
    """Current draft state used to recommend the next pick."""

    team_id: int | None = Field(
        default=None,
        ge=1,
    )

    league_id: int | None = Field(
        default=None,
        ge=1,
    )

    season: int = Field(
        default=2026,
        ge=1999,
        le=2100,
    )

    scoring_format: ScoringFormat = "ppr"

    drafted_player_ids: list[str] = Field(
        default_factory=list,
        max_length=1000,
    )

    round: int = Field(
        default=1,
        ge=1,
        le=30,
    )

    pick: int = Field(
        default=1,
        ge=1,
        le=500,
    )

    round_count: int = Field(
        default=16,
        ge=1,
        le=30,
    )

    week: int | None = Field(
        default=None,
        ge=1,
        le=22,
    )

    include_ai: bool = False

    is_user_turn: bool = True

    @model_validator(mode="after")
    def validate_drafted_players(
        self,
    ) -> "DraftRecommendationRequest":
        """Normalize and reject duplicate drafted-player IDs."""
        normalized_player_ids = [
            player_id.strip()
            for player_id in self.drafted_player_ids
            if player_id.strip()
        ]

        if len(normalized_player_ids) != len(
            set(normalized_player_ids)
        ):
            raise ValueError(
                "drafted_player_ids cannot contain duplicate player IDs."
            )

        self.drafted_player_ids = normalized_player_ids
        return self


class DraftRecommendationResponse(BaseModel):
    """Recommended selection and supporting draft information."""

    season: int = Field(
        ge=1999,
        le=2100,
    )

    scoring_format: ScoringFormat

    round: int = Field(
        ge=1,
    )

    pick: int = Field(
        ge=1,
    )

    recommended_player: DraftBoardPlayer

    final_recommended_player: DraftBoardPlayer | None = None

    recommendation_source: RecommendationSource = "algorithm"

    ai_override_reason: str | None = None

    alternatives: list[DraftBoardPlayer] = Field(
        description=(
            "Highest-ranked alternatives after the primary recommendation."
        ),
    )

    best_available: list[DraftBoardPlayer] = Field(
        description=(
            "Best remaining players based on the complete draft score."
        ),
    )

    position_needs: list[PositionNeed]

    roster_counts: dict[
        SupportedDraftPosition,
        int,
    ]

    replacement_levels: dict[
        SupportedDraftPosition,
        float,
    ]

    score_breakdown: DraftRecommendationScoreBreakdown

    team_context: DraftRecommendationTeamContext

    recommendation_type: DraftRecommendationType

    reason_points: list[str] = Field(
        min_length=2,
        max_length=5,
    )

    next_best_comparison: DraftNextBestComparison

    reason: str = Field(
        min_length=1,
        description=(
            "Plain-language explanation for the recommended selection."
        ),
    )

    ai_analysis: AIAdvisorResponse | None = None

    ai_status: str | None = None


class DraftSessionCreate(BaseModel):
    """Payload for creating a live draft session."""

    league_name: str = Field(min_length=1, max_length=150)
    user_team_name: str = Field(min_length=1, max_length=150)
    name: str | None = Field(default=None, max_length=150)
    season: int = Field(default=2026, ge=1999, le=2100)
    scoring_format: ScoringFormat = "ppr"
    team_count: int = Field(default=12, ge=2, le=32)
    round_count: int = Field(default=16, ge=1, le=40)
    draft_position: int = Field(default=1, ge=1, le=32)
    draft_type: DraftType = "snake"
    qb_slots: int = Field(default=1, ge=0, le=4)
    rb_slots: int = Field(default=2, ge=0, le=6)
    wr_slots: int = Field(default=2, ge=0, le=6)
    te_slots: int = Field(default=1, ge=0, le=4)
    flex_slots: int = Field(default=1, ge=0, le=4)
    superflex_slots: int = Field(default=0, ge=0, le=3)
    dst_slots: int = Field(default=1, ge=0, le=3)
    bench_slots: int = Field(default=7, ge=0, le=20)
    ir_slots: int = Field(default=0, ge=0, le=10)
    draft_pick_seconds: int = Field(default=90, ge=15, le=600)
    fantasy_team_id: int | None = Field(default=None, ge=1)
    use_existing_fantasy_team: bool = False

    @field_validator("league_name", "user_team_name", "name")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Value cannot be blank.")
        return stripped_value

    @model_validator(mode="after")
    def validate_draft_position(self) -> "DraftSessionCreate":
        """Ensure the draft position fits the league size."""
        if self.draft_position > self.team_count:
            raise ValueError(
                "draft_position cannot be greater than team_count."
            )
        return self


class DraftSessionSummary(BaseModel):
    """Lightweight draft session row for resume lists."""

    id: int
    league_id: int | None
    fantasy_team_id: int | None
    name: str
    season: int
    scoring_format: ScoringFormat
    team_count: int
    round_count: int
    draft_position: int
    draft_type: DraftType
    qb_slots: int = 1
    rb_slots: int = 2
    wr_slots: int = 2
    te_slots: int = 1
    flex_slots: int = 1
    superflex_slots: int = 0
    dst_slots: int = 1
    bench_slots: int = 7
    ir_slots: int = 0
    draft_pick_seconds: int = 90
    current_overall_pick: int
    current_pick_started_at: datetime | None = None
    paused_remaining_seconds: int | None = None
    status: DraftSessionStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DraftPickResponse(BaseModel):
    """Recorded draft pick with player display fields."""

    id: int
    draft_session_id: int
    overall_pick: int
    round: int
    pick_in_round: int
    drafting_team_position: int
    fantasy_team_id: int | None = None
    fantasy_team_name: str | None = None
    fantasy_team_manager_name: str | None = None
    player_id: str
    is_user_pick: bool
    created_at: datetime
    display_name: str
    headshot: str | None
    position: SupportedDraftPosition | None
    team: str | None
    estimated_ppr: float


class DraftPickCreate(BaseModel):
    """Payload for recording the current draft pick."""

    player_id: str = Field(min_length=1, max_length=30)
    is_user_pick: bool = False

    @field_validator("player_id")
    @classmethod
    def normalize_player_id(cls, value: str) -> str:
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Player ID cannot be blank.")
        return stripped_value


class DraftPickState(BaseModel):
    """Calculated current draft position state."""

    current_round: int
    overall_pick: int
    pick_in_round: int
    team_currently_selecting: int | None
    team_currently_selecting_name: str | None = None
    manager_currently_selecting_name: str | None = None
    user_next_pick: int | None
    selections_until_user_turn: int | None
    is_user_turn: bool
    is_complete: bool


class DraftRosterSlot(BaseModel):
    """One displayed slot in the user's drafted team panel."""

    roster_slot: str
    is_starter: bool
    player: DraftBoardPlayer | None = None


class DraftRosterSummary(BaseModel):
    """User drafted-team summary for a session."""

    slots: list[DraftRosterSlot]
    total_estimated_ppr: float
    draft_score: float
    draft_grade: str
    drafted_player_count: int
    starter_count: int
    bench_count: int
    starter_slots_filled: int
    bench_slots_filled: int
    strongest_position: SupportedDraftPosition | None
    weakest_position: SupportedDraftPosition | None
    position_needs: list[PositionNeed]


class DraftLeagueTeamGrade(BaseModel):
    """Completed draft summary for one league team."""

    fantasy_team_id: int
    team_name: str
    manager_name: str | None = None
    draft_position: int | None = None
    drafted_player_count: int
    starter_slots_filled: int
    starter_count: int
    bench_slots_filled: int
    bench_count: int
    total_estimated_ppr: float
    draft_score: float
    draft_grade: str


class DraftSessionDetailResponse(BaseModel):
    """Complete live draft session state."""

    session: DraftSessionSummary
    pick_state: DraftPickState
    picks: list[DraftPickResponse]
    drafted_player_ids: list[str]
    recommendation: DraftRecommendationResponse | None
    board: DraftBoardResponse | None
    user_roster: DraftRosterSummary
    league_team_grades: list[DraftLeagueTeamGrade] = Field(
        default_factory=list,
    )


class DraftSessionListResponse(BaseModel):
    """Resumable draft sessions."""

    sessions: list[DraftSessionSummary]
