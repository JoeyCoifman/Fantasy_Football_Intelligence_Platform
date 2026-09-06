"""Pydantic schemas for the Fantasy IQ Context Engine."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


ContextAvailability = Literal[
    "available",
    "partial",
    "unavailable",
]

TrendDirection = Literal[
    "up",
    "down",
    "stable",
    "insufficient_data",
]

MatchupRating = Literal[
    "excellent",
    "favorable",
    "neutral",
    "difficult",
    "very_difficult",
    "unknown",
]


class GameContext(BaseModel):
    """Scheduled-game context for a player."""

    available: bool = False

    game_id: str | None = None
    season: int
    week: int

    team: str | None = None
    opponent: str | None = None

    home_away: Literal[
        "home",
        "away",
        "unknown",
    ] = "unknown"

    gameday: str | None = None
    gametime: str | None = None

    days_rest: int | None = None

    is_division_game: bool | None = None

    spread_line: float | None = None
    total_line: float | None = None

    team_moneyline: float | None = None

    is_bye_week: bool | None = None


class VenueContext(BaseModel):
    """Venue and playing-surface information."""

    availability: ContextAvailability = "unavailable"

    stadium_id: str | None = None
    stadium: str | None = None

    roof: str | None = None
    surface: str | None = None

    environment: Literal[
        "indoor",
        "outdoor",
        "retractable",
        "unknown",
    ] = "unknown"


class WeatherContext(BaseModel):
    """
    Weather information stored with the NFL game record.

    This represents database-provided game weather, not a live forecast.
    """

    availability: ContextAvailability = "unavailable"

    temperature_f: float | None = None
    wind_mph: float | None = None

    impact: Literal[
        "neutral",
        "wind_risk",
        "cold_risk",
        "heat_risk",
        "multiple_risks",
        "indoor",
        "unknown",
    ] = "unknown"

    notes: list[str] = Field(
        default_factory=list,
    )


class UsageTrendContext(BaseModel):
    """Recent player workload and fantasy-production context."""

    availability: ContextAvailability = "unavailable"

    games_analyzed: int = 0

    fantasy_points_per_game: float | None = None

    attempts_per_game: float | None = None
    carries_per_game: float | None = None
    targets_per_game: float | None = None
    receptions_per_game: float | None = None

    target_share: float | None = None
    air_yards_share: float | None = None
    wopr: float | None = None

    recent_three_game_ppg: float | None = None
    previous_three_game_ppg: float | None = None

    fantasy_trend: TrendDirection = (
        "insufficient_data"
    )

    workload_trend: TrendDirection = (
        "insufficient_data"
    )


class DefensiveMatchupContext(BaseModel):
    """Historical opponent performance against a fantasy position."""

    availability: ContextAvailability = "unavailable"

    opponent: str | None = None
    position: str | None = None

    games_analyzed: int = 0

    opponent_points_allowed_per_game: float | None = None
    league_average_points_allowed: float | None = None

    difference_from_league_average: float | None = None

    matchup_rating: MatchupRating = "unknown"


class PlayerContextResponse(BaseModel):
    """Unified contextual analysis for one fantasy player."""

    player_id: str
    display_name: str

    position: str | None = None
    team: str | None = None

    season: int
    week: int
    scoring_format: str

    game: GameContext

    venue: VenueContext

    weather: WeatherContext

    usage: UsageTrendContext

    defensive_matchup: DefensiveMatchupContext

    context_availability: ContextAvailability

    warnings: list[str] = Field(
        default_factory=list,
    )