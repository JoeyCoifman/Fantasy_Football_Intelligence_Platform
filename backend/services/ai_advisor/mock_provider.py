"""Development fallback provider for Fantasy IQ."""

from __future__ import annotations

from typing import Any

from services.ai_advisor.provider import (
    AIProvider,
)


class MockAIProvider(AIProvider):
    """Deterministic provider used when no LLM is configured."""

    name = "mock"

    def generate_json(
        self,
        *,
        system_prompt: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "decision": (
                "Use the Fantasy IQ recommendation."
            ),
            "decision_code": "neutral",
            "agreement_with_algorithm": (
                "agree"
            ),
            "summary": (
                "AI provider is running in mock mode. "
                "Fantasy IQ context remains available."
            ),
            "key_reasons": [
                "Fantasy IQ analytics remain available.",
                "Context data was collected successfully.",
            ],
            "risks": [
                "Ollama or OpenRouter is not currently active."
            ],
            "context_that_mattered": [],
            "confidence": 0.5,
            "recommended_player_id": None,
            "trade_action": None,
        }
