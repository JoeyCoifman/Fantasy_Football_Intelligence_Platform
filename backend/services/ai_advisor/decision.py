"""Validated final-decision helpers for AI Advisor outputs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from schemas.ai_advisor import (
    AIAdvisorDecisionMetadata,
    AIAdvisorResponse,
)


AI_OVERRIDE_CONFIDENCE_THRESHOLD = 0.65
DecisionVerdict = Literal[
    "ACCEPT",
    "LEAN_ACCEPT",
    "NEUTRAL",
    "LEAN_REJECT",
    "REJECT",
]
DecisionAgreement = Literal[
    "agree",
    "disagree",
    "uncertain",
    "not_applicable",
]
RecommendationSource = Literal[
    "algorithm",
    "ai_override",
]


@dataclass(frozen=True)
class ResolvedDecision:
    """Application-resolved agreement and final decision."""

    algorithm_verdict: DecisionVerdict
    ai_verdict: DecisionVerdict | None
    ai_agreement: DecisionAgreement
    ai_confidence: float
    ai_override_applied: bool
    final_verdict: DecisionVerdict
    final_verdict_source: RecommendationSource

    def to_metadata(self) -> AIAdvisorDecisionMetadata:
        """Return schema metadata for API responses."""
        return AIAdvisorDecisionMetadata(
            algorithm_verdict=self.algorithm_verdict,
            ai_verdict=self.ai_verdict,
            ai_agreement=self.ai_agreement,
            ai_confidence=self.ai_confidence,
            ai_override_applied=self.ai_override_applied,
            final_verdict=self.final_verdict,
            final_verdict_source=self.final_verdict_source,
        )


def normalize_decision_verdict(
    value: object,
) -> DecisionVerdict | None:
    """Normalize structured or prose decision values into a common verdict."""
    if value is None:
        return None

    normalized = (
        str(value)
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )

    exact_map: dict[str, DecisionVerdict] = {
        "accept": "ACCEPT",
        "accept_the_trade": "ACCEPT",
        "take": "ACCEPT",
        "take_the_trade": "ACCEPT",
        "lean_accept": "LEAN_ACCEPT",
        "slightly_accept": "LEAN_ACCEPT",
        "slightly_favor_accepting": "LEAN_ACCEPT",
        "slightly_favour_accepting": "LEAN_ACCEPT",
        "neutral": "NEUTRAL",
        "hold": "NEUTRAL",
        "fair": "NEUTRAL",
        "lean_reject": "LEAN_REJECT",
        "slightly_reject": "LEAN_REJECT",
        "slightly_favor_rejecting": "LEAN_REJECT",
        "slightly_favour_rejecting": "LEAN_REJECT",
        "reject": "REJECT",
        "reject_the_trade": "REJECT",
        "decline": "REJECT",
        "decline_the_trade": "REJECT",
    }

    if normalized.upper() in {
        "ACCEPT",
        "LEAN_ACCEPT",
        "NEUTRAL",
        "LEAN_REJECT",
        "REJECT",
    }:
        return normalized.upper()  # type: ignore[return-value]

    if normalized in exact_map:
        return exact_map[normalized]

    prose = normalized.replace("_", " ")

    if (
        "lean" in prose
        or "slightly" in prose
    ) and (
        "accept" in prose
        or "take" in prose
    ):
        return "LEAN_ACCEPT"

    if (
        "lean" in prose
        or "slightly" in prose
    ) and (
        "reject" in prose
        or "decline" in prose
    ):
        return "LEAN_REJECT"

    if (
        "accept" in prose
        or "take the trade" in prose
    ):
        return "ACCEPT"

    if (
        "reject" in prose
        or "decline" in prose
    ):
        return "REJECT"

    if (
        "neutral" in prose
        or "hold" in prose
        or "fair" in prose
    ):
        return "NEUTRAL"

    return None


def normalize_trade_ai_verdict(
    analysis: AIAdvisorResponse | None,
) -> DecisionVerdict | None:
    """Normalize an AI trade response into the common verdict enum."""
    if analysis is None:
        return None

    result = analysis.result

    if result.decision_code:
        normalized = normalize_decision_verdict(
            result.decision_code
        )
        if normalized:
            return normalized

    if result.trade_action:
        return normalize_decision_verdict(
            result.trade_action
        )

    return normalize_decision_verdict(
        result.decision
    )


def resolve_ai_decision(
    *,
    algorithm_verdict: DecisionVerdict,
    ai_verdict: DecisionVerdict | None,
    ai_confidence: float,
    override_threshold: float = AI_OVERRIDE_CONFIDENCE_THRESHOLD,
) -> ResolvedDecision:
    """Resolve agreement, override status, and final verdict."""
    if ai_verdict is None:
        return ResolvedDecision(
            algorithm_verdict=algorithm_verdict,
            ai_verdict=None,
            ai_agreement="not_applicable",
            ai_confidence=ai_confidence,
            ai_override_applied=False,
            final_verdict=algorithm_verdict,
            final_verdict_source="algorithm",
        )

    agreement = compare_decision_agreement(
        algorithm_verdict,
        ai_verdict,
    )

    override_applied = (
        agreement == "disagree"
        and ai_confidence >= override_threshold
    )

    return ResolvedDecision(
        algorithm_verdict=algorithm_verdict,
        ai_verdict=ai_verdict,
        ai_agreement=agreement,
        ai_confidence=ai_confidence,
        ai_override_applied=override_applied,
        final_verdict=(
            ai_verdict
            if override_applied
            else algorithm_verdict
        ),
        final_verdict_source=(
            "ai_override"
            if override_applied
            else "algorithm"
        ),
    )


def compare_decision_agreement(
    algorithm_verdict: DecisionVerdict,
    ai_verdict: DecisionVerdict,
) -> DecisionAgreement:
    """Compare normalized verdicts by direction."""
    algorithm_direction = decision_direction(
        algorithm_verdict
    )
    ai_direction = decision_direction(
        ai_verdict
    )

    if algorithm_direction == ai_direction:
        return "agree"

    if (
        algorithm_direction == 0
        or ai_direction == 0
    ):
        return "uncertain"

    return "disagree"


def decision_direction(
    verdict: DecisionVerdict,
) -> int:
    """Return positive, neutral, or negative direction."""
    if verdict in {
        "ACCEPT",
        "LEAN_ACCEPT",
    }:
        return 1

    if verdict in {
        "REJECT",
        "LEAN_REJECT",
    }:
        return -1

    return 0


def resolve_trade_ai_decision(
    *,
    algorithm_verdict: DecisionVerdict,
    analysis: AIAdvisorResponse | None,
) -> ResolvedDecision:
    """Resolve a trade AI response against the deterministic verdict."""
    return resolve_ai_decision(
        algorithm_verdict=algorithm_verdict,
        ai_verdict=normalize_trade_ai_verdict(
            analysis
        ),
        ai_confidence=(
            analysis.result.confidence
            if analysis is not None
            else 0.0
        ),
    )


def should_allow_ai_override(
    analysis: AIAdvisorResponse | None,
) -> bool:
    """Return whether an AI response can override deterministic output."""
    if analysis is None:
        return False

    result = analysis.result
    return (
        result.agreement_with_algorithm == "disagree"
        and result.confidence >= AI_OVERRIDE_CONFIDENCE_THRESHOLD
    )


def resolve_draft_override_player_id(
    *,
    analysis: AIAdvisorResponse | None,
    candidate_player_ids: list[str],
) -> str | None:
    """Return the AI-selected player ID only when it is a valid candidate."""
    if not should_allow_ai_override(analysis):
        return None

    selected_player_id = analysis.result.recommended_player_id

    if selected_player_id in set(candidate_player_ids):
        return selected_player_id

    return None


def resolve_trade_override_action(
    analysis: AIAdvisorResponse | None,
) -> Literal["accept", "reject", "hold"] | None:
    """Return a validated AI trade action when override rules pass."""
    if not should_allow_ai_override(analysis):
        return None

    action = analysis.result.trade_action

    if action in {"accept", "reject", "hold"}:
        return action

    return None
