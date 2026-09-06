"""Schemas for the Fantasy IQ AI Advisor."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


AIProviderName = Literal[
    "mock",
    "ollama",
    "openrouter",
]


class AIAdvisorResult(BaseModel):
    """Structured LLM reasoning response."""

    decision: str

    decision_code: Literal[
        "accept",
        "lean_accept",
        "neutral",
        "lean_reject",
        "reject",
    ] | None = None

    agreement_with_algorithm: Literal[
        "agree",
        "disagree",
        "uncertain",
        "not_applicable",
    ]

    summary: str

    key_reasons: list[str] = Field(
        default_factory=list,
    )

    risks: list[str] = Field(
        default_factory=list,
    )

    context_that_mattered: list[str] = Field(
        default_factory=list,
    )

    confidence: float = Field(
        default=0.5,
        ge=0,
        le=1,
    )

    recommended_player_id: str | None = None

    trade_action: Literal[
        "accept",
        "reject",
        "hold",
    ] | None = None


class AIAdvisorDecisionMetadata(BaseModel):
    """Application-resolved AI agreement and final-decision metadata."""

    algorithm_verdict: Literal[
        "ACCEPT",
        "LEAN_ACCEPT",
        "NEUTRAL",
        "LEAN_REJECT",
        "REJECT",
    ]

    ai_verdict: Literal[
        "ACCEPT",
        "LEAN_ACCEPT",
        "NEUTRAL",
        "LEAN_REJECT",
        "REJECT",
    ] | None = None

    ai_agreement: Literal[
        "agree",
        "disagree",
        "uncertain",
        "not_applicable",
    ]

    ai_confidence: float = Field(
        ge=0,
        le=1,
    )

    ai_override_applied: bool

    final_verdict: Literal[
        "ACCEPT",
        "LEAN_ACCEPT",
        "NEUTRAL",
        "LEAN_REJECT",
        "REJECT",
    ]

    final_verdict_source: Literal[
        "algorithm",
        "ai_override",
    ]


class AIPlayerAnalysisRequest(BaseModel):
    """Request AI analysis for one player."""

    player_id: str

    season: int

    week: int

    scoring_format: str = "ppr"


class AIDraftAnalysisRequest(BaseModel):
    """Request AI analysis for a draft decision."""

    league_id: int

    is_user_turn: bool

    season: int

    week: int

    scoring_format: str = "ppr"

    candidate_player_ids: list[str]

    algorithm_recommendation: dict[
        str,
        Any,
    ] = Field(
        default_factory=dict,
    )

    team_context: dict[
        str,
        Any,
    ] = Field(
        default_factory=dict,
    )


class AITradeAnalysisRequest(BaseModel):
    """Request AI analysis for a fantasy trade."""

    league_id: int

    season: int

    week: int

    scoring_format: str = "ppr"

    giving_player_ids: list[str]

    receiving_player_ids: list[str]

    algorithm_analysis: dict[
        str,
        Any,
    ] = Field(
        default_factory=dict,
    )

    team_context: dict[
        str,
        Any,
    ] = Field(
        default_factory=dict,
    )


class AIAdvisorResponse(BaseModel):
    """Complete response from the Fantasy IQ AI Advisor."""

    provider: AIProviderName

    model: str | None = None

    processing_time_seconds: float | None = Field(
        default=None,
        ge=0,
    )

    cached: bool = False

    result: AIAdvisorResult

    decision_metadata: AIAdvisorDecisionMetadata | None = None

    evidence: dict[
        str,
        Any,
    ]
