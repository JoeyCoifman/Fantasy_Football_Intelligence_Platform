"""Venue context helpers for Fantasy IQ."""

from __future__ import annotations

from models.game import Game


def classify_environment(
    roof: str | None,
) -> str:
    """Normalize NFL roof descriptions."""

    normalized = (
        roof or ""
    ).strip().lower()

    if not normalized:
        return "unknown"

    if any(
        value in normalized
        for value in (
            "dome",
            "indoors",
            "indoor",
            "closed",
        )
    ):
        return "indoor"

    if "retract" in normalized:
        return "retractable"

    if any(
        value in normalized
        for value in (
            "outdoor",
            "open",
            "outside",
        )
    ):
        return "outdoor"

    return "unknown"


def build_venue_context(
    game: Game | None,
) -> dict:
    """Build stadium and surface context."""

    if game is None:
        return {
            "availability": "unavailable",
            "stadium_id": None,
            "stadium": None,
            "roof": None,
            "surface": None,
            "environment": "unknown",
        }

    has_information = any(
        (
            game.stadium_id,
            game.stadium,
            game.roof,
            game.surface,
        )
    )

    return {
        "availability": (
            "available"
            if has_information
            else "unavailable"
        ),
        "stadium_id": game.stadium_id,
        "stadium": game.stadium,
        "roof": game.roof,
        "surface": game.surface,
        "environment": (
            classify_environment(
                game.roof
            )
        ),
    }