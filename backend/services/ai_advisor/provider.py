"""Provider interface for Fantasy IQ AI reasoning."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Abstract AI provider."""

    name: str = "unknown"

    @abstractmethod
    def generate_json(
        self,
        *,
        system_prompt: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Return structured JSON reasoning."""
        raise NotImplementedError