"""Stored game-weather context for Fantasy IQ."""

from __future__ import annotations

from models.game import Game

from services.context_engine.venue import (
    classify_environment,
)


def build_weather_context(
    game: Game | None,
) -> dict:
    """
    Build weather context from stored NFL game data.

    This intentionally does not claim to provide a live weather forecast.
    """

    if game is None:
        return {
            "availability": "unavailable",
            "temperature_f": None,
            "wind_mph": None,
            "impact": "unknown",
            "notes": [],
        }

    environment = classify_environment(
        game.roof
    )

    if environment == "indoor":
        return {
            "availability": "available",
            "temperature_f": game.temp,
            "wind_mph": game.wind,
            "impact": "indoor",
            "notes": [
                "Game is expected to be protected from outdoor weather conditions."
            ],
        }

    has_temperature = (
        game.temp is not None
    )

    has_wind = (
        game.wind is not None
    )

    if (
        not has_temperature
        and not has_wind
    ):
        return {
            "availability": "unavailable",
            "temperature_f": None,
            "wind_mph": None,
            "impact": "unknown",
            "notes": [],
        }

    notes: list[str] = []

    wind_risk = (
        game.wind is not None
        and game.wind >= 15
    )

    cold_risk = (
        game.temp is not None
        and game.temp <= 32
    )

    heat_risk = (
        game.temp is not None
        and game.temp >= 90
    )

    if wind_risk:
        notes.append(
            "Stored wind speed is high enough to merit fantasy consideration."
        )

    if cold_risk:
        notes.append(
            "Stored temperature is at or below freezing."
        )

    if heat_risk:
        notes.append(
            "Stored temperature indicates very hot conditions."
        )

    risk_count = sum(
        (
            wind_risk,
            cold_risk,
            heat_risk,
        )
    )

    if risk_count > 1:
        impact = "multiple_risks"

    elif wind_risk:
        impact = "wind_risk"

    elif cold_risk:
        impact = "cold_risk"

    elif heat_risk:
        impact = "heat_risk"

    else:
        impact = "neutral"

    availability = (
        "available"
        if has_temperature
        and has_wind
        else "partial"
    )

    return {
        "availability": availability,
        "temperature_f": game.temp,
        "wind_mph": game.wind,
        "impact": impact,
        "notes": notes,
    }