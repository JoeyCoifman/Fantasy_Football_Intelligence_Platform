"""Reusable player-level analytics for Fantasy IQ."""

from __future__ import annotations

from services.analytics_engine.constants import (
    BASE_VALUE_SCALE,
    DEFAULT_EXPECTED_GAMES,
)


def normalize_position(
    position: str | None,
) -> str:
    """Normalize an NFL position for fantasy analytics."""
    normalized_position = (
        position or ""
    ).strip().upper()

    if normalized_position == "DEF":
        return "DST"

    return normalized_position


def calculate_fantasy_points_per_game(
    *,
    total_fantasy_points: float,
    games_played: int,
) -> float:
    """Calculate fantasy points per game safely."""
    safe_games_played = max(
        int(games_played),
        0,
    )

    if safe_games_played == 0:
        return 0.0

    return round(
        max(
            float(total_fantasy_points),
            0.0,
        )
        / safe_games_played,
        2,
    )


def calculate_value_over_replacement(
    *,
    fantasy_points_per_game: float,
    replacement_level: float,
) -> float:
    """Calculate player fantasy production above replacement level."""
    safe_fantasy_points_per_game = max(
        float(fantasy_points_per_game),
        0.0,
    )

    safe_replacement_level = max(
        float(replacement_level),
        0.0,
    )

    return round(
        safe_fantasy_points_per_game
        - safe_replacement_level,
        2,
    )


def calculate_reliability_multiplier(
    games_played: int,
) -> float:
    """Reward players with a larger and more reliable sample."""
    safe_games_played = max(
        int(games_played),
        0,
    )

    if safe_games_played >= 14:
        return 1.0

    if safe_games_played >= 10:
        return 0.96

    if safe_games_played >= 6:
        return 0.90

    if safe_games_played >= 3:
        return 0.82

    if safe_games_played >= 1:
        return 0.70

    return 0.40


def calculate_workload_bonus(
    *,
    position: str | None,
    attempts: int,
    carries: int,
    targets: int,
    field_goals_made: int = 0,
    field_goals_attempted: int = 0,
    extra_points_made: int = 0,
    extra_points_attempted: int = 0,
    field_goals_made_40_49: int = 0,
    field_goals_made_50_59: int = 0,
    field_goals_made_60_plus: int = 0,
) -> float:
    """Apply the shared Fantasy IQ opportunity-volume bonus."""
    normalized_position = normalize_position(
        position,
    )

    if normalized_position == "QB":
        return round(
            min(
                max(int(attempts), 0) / 500,
                1.0,
            )
            * 6.0,
            2,
        )

    if normalized_position == "RB":
        opportunities = max(
            int(carries),
            0,
        ) + max(
            int(targets),
            0,
        )

        return round(
            min(
                opportunities / 300,
                1.0,
            )
            * 8.0,
            2,
        )

    if normalized_position in {
        "WR",
        "TE",
    }:
        return round(
            min(
                max(int(targets), 0) / 150,
                1.0,
            )
            * 8.0,
            2,
        )

    if normalized_position == "K":
        made_field_goals = max(
            int(field_goals_made),
            0,
        )
        attempted_field_goals = max(
            int(field_goals_attempted),
            made_field_goals,
        )
        made_extra_points = max(
            int(extra_points_made),
            0,
        )
        attempted_extra_points = max(
            int(extra_points_attempted),
            made_extra_points,
        )
        long_field_goal_value = (
            max(int(field_goals_made_40_49), 0)
            * 1.5
            + max(int(field_goals_made_50_59), 0)
            * 3.0
            + max(int(field_goals_made_60_plus), 0)
            * 4.0
        )
        field_goal_accuracy = (
            made_field_goals
            / attempted_field_goals
            if attempted_field_goals > 0
            else 0.0
        )
        total_kicking_attempts = (
            attempted_field_goals
            + attempted_extra_points
        )
        volume_bonus = min(
            total_kicking_attempts / 55,
            1.0,
        ) * 4.0
        accuracy_bonus = max(
            field_goal_accuracy - 0.75,
            0.0,
        ) * 8.0
        distance_bonus = min(
            long_field_goal_value / 20,
            1.0,
        ) * 4.0

        return round(
            volume_bonus
            + accuracy_bonus
            + distance_bonus,
            2,
        )

    return 0.0


def calculate_elite_player_premium(
    value_over_replacement: float,
) -> float:
    """Reward players who provide a large advantage over replacement."""
    safe_value = float(
        value_over_replacement,
    )

    if safe_value >= 9:
        return 12.0

    if safe_value >= 6:
        return 7.0

    if safe_value >= 3:
        return 3.0

    return 0.0


def calculate_estimated_season_points(
    *,
    fantasy_points_per_game: float,
    expected_games: int = DEFAULT_EXPECTED_GAMES,
) -> float:
    """
    Estimate full-season fantasy production from historical PPG.

    This is a historical production estimate, not a true projection.
    """
    safe_fantasy_points_per_game = max(
        float(fantasy_points_per_game),
        0.0,
    )

    safe_expected_games = max(
        int(expected_games),
        0,
    )

    return round(
        safe_fantasy_points_per_game
        * safe_expected_games,
        2,
    )


def calculate_player_workload_bonus(
    *,
    position: str | None,
    attempts: int = 0,
    carries: int = 0,
    targets: int = 0,
    field_goals_made: int = 0,
    field_goals_attempted: int = 0,
    extra_points_made: int = 0,
    extra_points_attempted: int = 0,
    field_goals_made_40_49: int = 0,
    field_goals_made_50_59: int = 0,
    field_goals_made_60_plus: int = 0,
) -> float:
    """Calculate workload using the shared Fantasy IQ rules."""
    return round(
        calculate_workload_bonus(
            position=normalize_position(
                position,
            ),
            attempts=max(
                int(attempts),
                0,
            ),
            carries=max(
                int(carries),
                0,
            ),
            targets=max(
                int(targets),
                0,
            ),
            field_goals_made=max(
                int(field_goals_made),
                0,
            ),
            field_goals_attempted=max(
                int(field_goals_attempted),
                0,
            ),
            extra_points_made=max(
                int(extra_points_made),
                0,
            ),
            extra_points_attempted=max(
                int(extra_points_attempted),
                0,
            ),
            field_goals_made_40_49=max(
                int(field_goals_made_40_49),
                0,
            ),
            field_goals_made_50_59=max(
                int(field_goals_made_50_59),
                0,
            ),
            field_goals_made_60_plus=max(
                int(field_goals_made_60_plus),
                0,
            ),
        ),
        2,
    )


def build_player_value_metrics(
    *,
    fantasy_points_per_game: float,
    replacement_level: float,
    games_played: int,
    position: str | None,
    attempts: int = 0,
    carries: int = 0,
    targets: int = 0,
    field_goals_made: int = 0,
    field_goals_attempted: int = 0,
    extra_points_made: int = 0,
    extra_points_attempted: int = 0,
    field_goals_made_40_49: int = 0,
    field_goals_made_50_59: int = 0,
    field_goals_made_60_plus: int = 0,
) -> dict[str, float]:
    """
    Build the reusable player-value metrics shared by platform features.

    This function does not include roster-specific or draft-specific
    adjustments.
    """
    safe_fantasy_points_per_game = max(
        float(fantasy_points_per_game),
        0.0,
    )

    safe_replacement_level = max(
        float(replacement_level),
        0.0,
    )

    safe_games_played = max(
        int(games_played),
        0,
    )

    value_over_replacement = (
        calculate_value_over_replacement(
            fantasy_points_per_game=(
                safe_fantasy_points_per_game
            ),
            replacement_level=(
                safe_replacement_level
            ),
        )
    )

    reliability_multiplier = (
        calculate_reliability_multiplier(
            safe_games_played,
        )
    )

    workload_bonus = (
        calculate_player_workload_bonus(
            position=position,
            attempts=attempts,
            carries=carries,
            targets=targets,
            field_goals_made=(
                field_goals_made
            ),
            field_goals_attempted=(
                field_goals_attempted
            ),
            extra_points_made=(
                extra_points_made
            ),
            extra_points_attempted=(
                extra_points_attempted
            ),
            field_goals_made_40_49=(
                field_goals_made_40_49
            ),
            field_goals_made_50_59=(
                field_goals_made_50_59
            ),
            field_goals_made_60_plus=(
                field_goals_made_60_plus
            ),
        )
    )

    elite_player_premium = (
        calculate_elite_player_premium(
            value_over_replacement,
        )
    )

    value_component = (
        max(
            value_over_replacement,
            0.0,
        )
        * BASE_VALUE_SCALE
        * reliability_multiplier
    )

    player_value = round(
        value_component
        + workload_bonus
        + elite_player_premium,
        2,
    )

    estimated_season_points = (
        calculate_estimated_season_points(
            fantasy_points_per_game=(
                safe_fantasy_points_per_game
            ),
        )
    )

    return {
        "fantasy_points_per_game": round(
            safe_fantasy_points_per_game,
            2,
        ),
        "replacement_level": round(
            safe_replacement_level,
            2,
        ),
        "value_over_replacement": (
            value_over_replacement
        ),
        "reliability_multiplier": round(
            reliability_multiplier,
            2,
        ),
        "workload_bonus": workload_bonus,
        "elite_player_premium": round(
            elite_player_premium,
            2,
        ),
        "player_value": player_value,
        "estimated_season_points": (
            estimated_season_points
        ),
    }
