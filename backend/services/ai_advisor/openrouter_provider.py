"""OpenRouter-compatible provider for Fantasy IQ."""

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


class OpenRouterProvider(AIProvider):

    name = "openrouter"

    def __init__(self) -> None:

        self.api_key = settings.OPENROUTER_API_KEY

        if not self.api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not configured."
            )

        self.model = settings.OPENROUTER_MODEL

        self.base_url = validated_http_url(
            settings.OPENROUTER_BASE_URL,
            require_https=True,
        )

    def generate_json(
        self,
        *,
        system_prompt: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:

        body = {
            "model": self.model,
            "response_format": {
                "type": "json_object"
            },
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
            f"{self.base_url}/chat/completions",
            data=json.dumps(
                body
            ).encode(
                "utf-8"
            ),
            headers={
                "Authorization": (
                    f"Bearer {self.api_key}"
                ),
                "Content-Type": (
                    "application/json"
                ),
            },
            method="POST",
        )

        with urlopen(  # nosec B310 - base URL is restricted to HTTPS.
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
            raw[
                "choices"
            ][0][
                "message"
            ][
                "content"
            ]
        )

        return json.loads(
            content
        )
