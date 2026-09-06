"""Tests for AI Advisor service response handling."""

import os

os.environ.setdefault(
    "DATABASE_URL",
    "sqlite://",
)

from schemas.ai_advisor import (
    AIAdvisorResponse,
    AIAdvisorResult,
)
from services.ai_advisor.advisor_service import (
    AIAdvisorService,
)


def test_normalizes_object_items_in_text_lists():
    normalized = AIAdvisorService._normalize_provider_result(
        {
            "decision": "Hold",
            "decision_code": "LEAN REJECT",
            "agreement_with_algorithm": "uncertain",
            "summary": "Small edge, not enough context.",
            "key_reasons": [
                {
                    "reason": "You Receive has a small value edge."
                },
                {
                    "player": {
                        "display_name": "Joe Burrow"
                    }
                },
            ],
            "risks": {
                "risk": "Context is incomplete."
            },
            "context_that_mattered": [
                {
                    "field": "fairness_score"
                }
            ],
            "confidence": 0.6,
            "trade_action": "HOLD",
        }
    )

    assert normalized["decision_code"] == "lean_reject"
    assert normalized["key_reasons"][0] == (
        "You Receive has a small value edge."
    )
    assert "Joe Burrow" in normalized["key_reasons"][1]
    assert normalized["risks"] == [
        "Context is incomplete."
    ]
    assert normalized["context_that_mattered"] == [
        "fairness_score"
    ]
    assert normalized["trade_action"] == "hold"


def test_normalizes_ranked_draft_players_response():
    normalized = AIAdvisorService._normalize_provider_result(
        {
            "players": [
                {
                    "player_id": "00-TEST",
                    "display_name": "Test Runner",
                    "reason": "Best supplied projection in the candidate set.",
                }
            ],
            "decision_code": None,
        },
        evidence={
            "task": "draft_analysis",
            "baseline_recommendation": {
                "recommended_player": {
                    "display_name": "Baseline Receiver",
                }
            },
        },
    )

    result = AIAdvisorResult(**normalized)

    assert result.decision == (
        "Consider Test Runner at this pick."
    )
    assert result.agreement_with_algorithm == (
        "not_applicable"
    )
    assert result.summary == (
        "Test Runner: Best supplied projection in the candidate set."
    )
    assert result.key_reasons == [
        "Test Runner: Best supplied projection in the candidate set."
    ]
    assert result.confidence == 0.5
    assert result.recommended_player_id == "00-TEST"


def test_normalizes_missing_and_invalid_scalar_fields():
    normalized = AIAdvisorService._normalize_provider_result(
        {
            "decision": {
                "text": "Take the safer player."
            },
            "agreement_with_algorithm": "maybe",
            "summary": None,
            "confidence": "very high",
            "trade_action": {"action": "accept"},
            "recommended_player_id": 123,
        }
    )

    result = AIAdvisorResult(**normalized)

    assert result.decision == "Take the safer player."
    assert result.summary
    assert result.agreement_with_algorithm == (
        "not_applicable"
    )
    assert result.confidence == 0.5
    assert result.trade_action is None
    assert result.recommended_player_id is None


def test_backfills_draft_reasons_from_evidence():
    normalized = AIAdvisorService._normalize_provider_result(
        {
            "decision": "Keep the top pick.",
            "agreement_with_algorithm": "not applicable",
            "summary": None,
            "confidence": 50,
        },
        evidence={
            "task": "draft_analysis",
            "baseline_recommendation": {
                "recommended_player": {
                    "display_name": "Jonathan Taylor",
                },
                "reason_points": [
                    "Jonathan Taylor fills the top roster need.",
                    "He has the strongest available projected PPG.",
                ],
                "team_context": {
                    "biggest_need": "RB",
                    "open_starter_slots": 4,
                },
            },
        },
    )

    result = AIAdvisorResult(**normalized)

    assert result.summary == (
        "Jonathan Taylor fills the top roster need."
    )
    assert result.key_reasons[:2] == [
        "Jonathan Taylor fills the top roster need.",
        "He has the strongest available projected PPG.",
    ]
    assert result.confidence == 0.5


def test_draft_analysis_uses_recommendation_verdict_for_metadata():
    service = AIAdvisorService.__new__(
        AIAdvisorService
    )

    response = AIAdvisorResponse(
        provider="mock",
        model=None,
        processing_time_seconds=0.01,
        result=AIAdvisorResult(
            decision="Take the receiver",
            decision_code="reject",
            agreement_with_algorithm="disagree",
            summary="The context favors the alternate pick.",
            key_reasons=[],
            risks=[],
            context_that_mattered=[],
            confidence=0.9,
            recommended_player_id="WR-HIGH",
            trade_action=None,
        ),
        evidence={},
    )

    service._compact_player_context = lambda **_: {}
    service._run = lambda _: response

    result = service.draft_analysis(
        candidate_player_ids=[
            "RB-HIGH",
            "WR-HIGH",
        ],
        season=2025,
        week=1,
        scoring_format="ppr",
        league_id=1,
        algorithm_recommendation={
            "algorithm_verdict": "ACCEPT"
        },
        team_context={},
    )

    assert result.decision_metadata is not None
    assert (
        result.decision_metadata.algorithm_verdict
        == "ACCEPT"
    )
    assert (
        result.decision_metadata.final_verdict_source
        == "ai_override"
    )
