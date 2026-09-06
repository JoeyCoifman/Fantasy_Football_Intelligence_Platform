"""Tests for application-owned AI decision agreement resolution."""

from services.ai_advisor.decision import (
    normalize_decision_verdict,
    resolve_ai_decision,
)


def test_same_negative_direction_agrees_despite_low_confidence():
    resolved = resolve_ai_decision(
        algorithm_verdict="REJECT",
        ai_verdict="REJECT",
        ai_confidence=0.50,
    )

    assert resolved.ai_agreement == "agree"
    assert resolved.ai_override_applied is False
    assert resolved.final_verdict == "REJECT"
    assert resolved.final_verdict_source == "algorithm"


def test_same_positive_direction_agrees_despite_low_confidence():
    resolved = resolve_ai_decision(
        algorithm_verdict="LEAN_ACCEPT",
        ai_verdict="ACCEPT",
        ai_confidence=0.50,
    )

    assert resolved.ai_agreement == "agree"
    assert resolved.ai_override_applied is False
    assert resolved.final_verdict == "LEAN_ACCEPT"


def test_opposite_direction_high_confidence_overrides():
    resolved = resolve_ai_decision(
        algorithm_verdict="ACCEPT",
        ai_verdict="REJECT",
        ai_confidence=0.80,
    )

    assert resolved.ai_agreement == "disagree"
    assert resolved.ai_override_applied is True
    assert resolved.final_verdict == "REJECT"
    assert resolved.final_verdict_source == "ai_override"


def test_opposite_direction_low_confidence_does_not_override():
    resolved = resolve_ai_decision(
        algorithm_verdict="ACCEPT",
        ai_verdict="REJECT",
        ai_confidence=0.50,
    )

    assert resolved.ai_agreement == "disagree"
    assert resolved.ai_override_applied is False
    assert resolved.final_verdict == "ACCEPT"


def test_neutral_vs_directional_is_uncertain():
    resolved = resolve_ai_decision(
        algorithm_verdict="NEUTRAL",
        ai_verdict="REJECT",
        ai_confidence=0.80,
    )

    assert resolved.ai_agreement == "uncertain"
    assert resolved.ai_override_applied is False
    assert resolved.final_verdict == "NEUTRAL"


def test_missing_ai_verdict_is_not_applicable():
    resolved = resolve_ai_decision(
        algorithm_verdict="REJECT",
        ai_verdict=None,
        ai_confidence=0.0,
    )

    assert resolved.ai_agreement == "not_applicable"
    assert resolved.ai_override_applied is False
    assert resolved.final_verdict == "REJECT"


def test_trade_decision_prose_normalizes():
    assert normalize_decision_verdict("Take the trade") == "ACCEPT"
    assert normalize_decision_verdict("Slightly favor accepting") == "LEAN_ACCEPT"
    assert normalize_decision_verdict("Decline") == "REJECT"
