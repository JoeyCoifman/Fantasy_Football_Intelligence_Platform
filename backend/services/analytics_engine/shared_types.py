"""Shared type definitions for the Fantasy IQ Analytics Engine."""

from __future__ import annotations

from typing import Literal, TypedDict


ScoringFormat = Literal[
    "standard",
    "ppr",
]


class PlayerValueMetrics(TypedDict):
    """Reusable player-value analytics."""

    fantasy_points_per_game: float
    replacement_level: float
    value_over_replacement: float
    reliability_multiplier: float
    workload_bonus: float
    elite_player_premium: float
    player_value: float
    estimated_season_points: float


class StarterCompletionMetrics(TypedDict):
    """Starting-lineup completion information."""

    filled_starter_slots: int
    total_starter_slots: int
    open_starter_slots: int
    completion_percentage: float


class LeagueTeamRanking(TypedDict):
    """One team appearing in league power rankings."""

    rank: int
    team_id: int
    team_name: str
    total_players: int
    starter_count: int
    bench_count: int
    starter_estimated_points: float
    bench_estimated_points: float
    total_estimated_points: float
    roster_balance_score: float
    bench_depth_score: float
    strongest_position: str | None
    weakest_position: str | None
    roster_completion_percentage: float


class LeaguePositionLeader(TypedDict):
    """Best fantasy team at one position."""

    position: str
    team_id: int
    team_name: str
    strength_score: float