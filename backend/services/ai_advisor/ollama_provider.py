"""Ollama provider for local Fantasy IQ AI reasoning."""

from __future__ import annotations

import json
from typing import Any
from urllib.request import (
    Request,
    urlopen,
)

from services.ai_advisor.provider import (
    AIProvider,
)
from app.config import settings
from app.url_security import validated_http_url


MAX_PROVIDER_RESPONSE_BYTES = 2_000_000


class OllamaProvider(AIProvider):
    """Local Ollama JSON provider."""

    name = "ollama"

    def __init__(self) -> None:
        self.base_url = validated_http_url(settings.OLLAMA_BASE_URL)

        self.model = settings.OLLAMA_MODEL

    def generate_json(
        self,
        *,
        system_prompt: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:

        body = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        system_prompt
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        payload
                    ),
                },
            ],
        }

        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(
                body
            ).encode(
                "utf-8"
            ),
            headers={
                "Content-Type": (
                    "application/json"
                )
            },
            method="POST",
        )

        with urlopen(  # nosec B310 - base URL is restricted to HTTP(S).
            request,
            timeout=settings.FANTASY_IQ_AI_TIMEOUT_SECONDS,
        ) as response:
            response_body = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
            if len(response_body) > MAX_PROVIDER_RESPONSE_BYTES:
                raise ValueError("AI provider response exceeded the size limit.")
            raw = json.loads(
                response_body
            )

        content = (
            raw.get(
                "message",
                {},
            ).get(
                "content",
                "{}",
            )
        )

        return json.loads(
            content
        )
