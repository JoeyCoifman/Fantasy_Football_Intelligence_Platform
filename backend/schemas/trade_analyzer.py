"""Pydantic schemas for the trade analyzer."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from schemas.ai_advisor import AIAdvisorResponse
from schemas.analytics import PlayerSeasonSummary


TradeRecommendation = Literal[
    "STRONGLY_FAVOURS_TEAM_A",
    "SLIGHTLY_FAVOURS_TEAM_A",
    "FAIR",
    "SLIGHTLY_FAVOURS_TEAM_B",
    "STRONGLY_FAVOURS_TEAM_B",
]

WinningSide = Literal[
    "TEAM_A",
    "TEAM_B",
    "EVEN",
]

TradeRecommendationSource = Literal[
    "algorithm",
    "ai_override",
]

TradeAlgorithmVerdict = Literal[
    "ACCEPT",
    "LEAN_ACCEPT",
    "NEUTRAL",
    "LEAN_REJECT",
    "REJECT",
]

TradeAIAgreement = Literal[
    "agree",
    "disagree",
    "uncertain",
    "not_applicable",
]

TradeFinalAction = Literal[
    "accept",
    "reject",
    "hold",
]

ScoringFormat = Literal[
    "standard",
    "ppr",
]


class TradeAnalyzeRequest(BaseModel):
    """Players and settings included in one trade analysis."""

    team_a_player_ids: list[str] = Field(
        min_length=1,
        max_length=10,
        description="Player IDs included on Team A's side.",
    )

    team_b_player_ids: list[str] = Field(
        min_length=1,
        max_length=10,
        description="Player IDs included on Team B's side.",
    )

    season: int = Field(
        default=2025,
        ge=1999,
        le=2100,
    )

    season_type: str | None = Field(
        default="REG",
        description=(
            "NFL season type used for the player-stat calculation, "
            "such as REG."
        ),
    )

    scoring_format: ScoringFormat = "ppr"

    league_id: int | None = Field(
        default=None,
        ge=1,
    )

    week: int = Field(
        default=1,
        ge=1,
        le=22,
    )

    team_context: dict[str, Any] = Field(
        default_factory=dict,
    )

    include_ai: bool = False

    fantasy_team_id: int | None = Field(
        default=None,
        ge=1,
        description=(
            "Optional saved fantasy team used for roster-adjusted analysis."
        ),
    )


class TradePlayerValue(BaseModel):
    """One player's season summary and calculated trade value."""

    player: PlayerSeasonSummary

    trade_value: float = Field(
        ge=0,
        description="Final replacement-based trade value.",
    )

    base_value: float = Field(
        ge=0,
        description="The player's fantasy points per game.",
    )

    replacement_level: float = Field(
        ge=0,
        description=(
            "Average fantasy points per game near the replacement "
            "cutoff for the player's position."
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
            "Multiplier based on the number of games in the sample."
        ),
    )

    workload_bonus: float = Field(
        ge=0,
        description=(
            "Additional value for repeatable passing, rushing, "
            "or receiving opportunity."
        ),
    )

    elite_player_premium: float = Field(
        ge=0,
        description=(
            "Additional premium for players with a large advantage "
            "over replacement."
        ),
    )

    explanation: str


class TradeSideResult(BaseModel):
    """Calculated values for one side of a trade."""

    players: list[TradePlayerValue]

    total_value: float = Field(
        ge=0,
    )

    average_value: float = Field(
        ge=0,
    )

    position_totals: dict[str, float]


class TradeRosterImpact(BaseModel):
    """Roster-adjusted effect of accepting the trade."""

    available: bool
    unavailable_reason: str | None = None
    raw_value_delta: float
    replacement_adjustment: float | None = None
    starter_impact: float | None = None
    position_need_adjustment: float | None = None
    depth_impact: float | None = None
    net_roster_impact: float | None = None
    pre_trade_starter_value: float | None = None
    post_trade_starter_value: float | None = None
    pre_trade_depth_value: float | None = None
    post_trade_depth_value: float | None = None


class TradeAnalyzeResponse(BaseModel):
    """Complete trade comparison response."""

    season: int
    season_type: str | None
    scoring_format: ScoringFormat

    replacement_levels: dict[str, float] = Field(
        description=(
            "Calculated replacement-level fantasy points per game "
            "for each supported position."
        ),
    )

    team_a: TradeSideResult
    team_b: TradeSideResult

    value_difference: float
    raw_value_sent: float
    raw_value_received: float
    raw_value_delta: float
    raw_value_delta_percent: float

    fairness_score: float = Field(
        ge=0,
        le=100,
    )
    trade_balance_score: float = Field(
        ge=0,
        le=100,
    )
    trade_balance_label: str

    roster_impact: TradeRosterImpact

    recommendation: TradeRecommendation
    winning_side: WinningSide

    summary: str
    algorithm_verdict: TradeAlgorithmVerdict
    algorithm_action: TradeFinalAction
    deterministic_reasons: list[str]

    final_action: TradeFinalAction | None = None
    final_verdict: TradeAlgorithmVerdict | None = None
    ai_verdict: TradeAlgorithmVerdict | None = None
    ai_agreement: TradeAIAgreement | None = None
    ai_confidence: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )
    ai_override_applied: bool = False

    recommendation_source: TradeRecommendationSource = "algorithm"
    final_verdict_source: TradeRecommendationSource = "algorithm"

    final_summary: str | None = None

    ai_analysis: AIAdvisorResponse | None = None

    ai_status: str | None = None
