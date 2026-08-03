"""Replacement-level trade-value calculations for redraft fantasy football."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    build_player_season_summary,
    scoring_column,
    season_filters,
)
from models.player import Player
from models.weekly_fantasy_stat import WeeklyFantasyStat


SUPPORTED_POSITIONS = (
    "QB",
    "RB",
    "WR",
    "TE",
)

REPLACEMENT_RANKS: dict[str, int] = {
    "QB": 12,
    "RB": 30,
    "WR": 36,
    "TE": 12,
}

REPLACEMENT_WINDOW_RADIUS = 2
MINIMUM_VALUE_OVER_REPLACEMENT = -5.0


def build_replacement_levels(
    *,
    database: Session,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
) -> dict[str, float]:
    """
    Calculate replacement-level fantasy points per game by position.

    Replacement level is calculated from the average fantasy points
    per game of players near each position's expected replacement rank.
    """
    points_column = scoring_column(scoring_format)

    filters = season_filters(
        season=season,
        season_type=season_type,
    )

    filters.append(
        WeeklyFantasyStat.position.in_(
            SUPPORTED_POSITIONS,
        )
    )

    statement = (
        select(
            WeeklyFantasyStat.player_id.label(
                "player_id",
            ),
            WeeklyFantasyStat.position.label(
                "position",
            ),
            func.count(
                func.distinct(
                    WeeklyFantasyStat.game_id,
                )
            ).label("games_played"),
            func.coalesce(
                func.sum(points_column),
                0,
            ).label("total_fantasy_points"),
        )
        .where(*filters)
        .group_by(
            WeeklyFantasyStat.player_id,
            WeeklyFantasyStat.position,
        )
    )

    rows = database.execute(
        statement,
    ).all()

    position_values: dict[
        str,
        list[float],
    ] = {
        position: []
        for position in SUPPORTED_POSITIONS
    }

    for row in rows:
        position = (
            row.position or ""
        ).upper()

        games_played = int(
            row.games_played or 0,
        )

        if (
            position not in position_values
            or games_played == 0
        ):
            continue

        total_points = float(
            row.total_fantasy_points or 0,
        )

        points_per_game = (
            total_points / games_played
        )

        position_values[position].append(
            points_per_game,
        )

    replacement_levels: dict[
        str,
        float,
    ] = {}

    for position in SUPPORTED_POSITIONS:
        ranked_values = sorted(
            position_values[position],
            reverse=True,
        )

        replacement_rank = (
            REPLACEMENT_RANKS[position]
        )

        replacement_levels[position] = (
            calculate_replacement_average(
                ranked_values=ranked_values,
                replacement_rank=replacement_rank,
            )
        )

    return replacement_levels


def calculate_replacement_average(
    *,
    ranked_values: list[float],
    replacement_rank: int,
) -> float:
    """
    Average players around a replacement cutoff.

    The replacement rank is one-based. For example, rank 12 represents
    the twelfth-highest fantasy points-per-game value.
    """
    if not ranked_values:
        return 0.0

    cutoff_index = replacement_rank - 1

    start_index = max(
        0,
        cutoff_index
        - REPLACEMENT_WINDOW_RADIUS,
    )

    end_index = min(
        len(ranked_values),
        cutoff_index
        + REPLACEMENT_WINDOW_RADIUS
        + 1,
    )

    replacement_window = ranked_values[
        start_index:end_index
    ]

    if not replacement_window:
        replacement_window = [
            ranked_values[-1]
        ]

    replacement_average = (
        sum(replacement_window)
        / len(replacement_window)
    )

    return round(
        replacement_average,
        2,
    )


def calculate_reliability_multiplier(
    games_played: int,
) -> float:
    """Reward players with a larger and more reliable sample."""
    if games_played >= 14:
        return 1.0

    if games_played >= 10:
        return 0.96

    if games_played >= 6:
        return 0.90

    if games_played >= 3:
        return 0.82

    if games_played >= 1:
        return 0.70

    return 0.40


def calculate_workload_bonus(
    *,
    position: str | None,
    attempts: int,
    carries: int,
    targets: int,
) -> float:
    """Apply a small bonus for repeatable opportunity volume."""
    normalized_position = (
        position or ""
    ).upper()

    if normalized_position == "QB":
        return round(
            min(
                attempts / 500,
                1.0,
            )
            * 6.0,
            2,
        )

    if normalized_position == "RB":
        opportunities = (
            carries + targets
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
                targets / 150,
                1.0,
            )
            * 8.0,
            2,
        )

    return 0.0


def calculate_elite_player_premium(
    value_over_replacement: float,
) -> float:
    """Reward players who provide a large advantage over replacement."""
    if value_over_replacement >= 9:
        return 12.0

    if value_over_replacement >= 6:
        return 7.0

    if value_over_replacement >= 3:
        return 3.0

    return 0.0


def calculate_trade_value_from_summary(
    *,
    summary: dict,
    replacement_levels: dict[str, float],
) -> dict:
    """Convert a season summary into a replacement-based trade value."""
    position = (
        summary.get("position")
        or ""
    ).upper()

    base_value = max(
        float(
            summary.get(
                "fantasy_points_per_game",
            )
            or 0
        ),
        0.0,
    )

    replacement_level = float(
        replacement_levels.get(
            position,
            0.0,
        )
    )

    raw_value_over_replacement = (
        base_value
        - replacement_level
    )

    value_over_replacement = max(
        raw_value_over_replacement,
        MINIMUM_VALUE_OVER_REPLACEMENT,
    )

    games_played = int(
        summary.get("games_played")
        or 0
    )

    reliability_multiplier = (
        calculate_reliability_multiplier(
            games_played,
        )
    )

    workload_bonus = (
        calculate_workload_bonus(
            position=position,
            attempts=int(
                summary.get("attempts")
                or 0
            ),
            carries=int(
                summary.get("carries")
                or 0
            ),
            targets=int(
                summary.get("targets")
                or 0
            ),
        )
    )

    elite_player_premium = (
        calculate_elite_player_premium(
            value_over_replacement,
        )
    )

    replacement_value_component = (
        max(
            value_over_replacement,
            0.0,
        )
        * 8.0
        * reliability_multiplier
    )

    trade_value = round(
        replacement_value_component
        + workload_bonus
        + elite_player_premium,
        2,
    )

    explanation = (
        f"{summary['display_name']} averages "
        f"{base_value:.2f} fantasy points per game. "
        f"The {position or 'unknown'} replacement level is "
        f"{replacement_level:.2f}, producing "
        f"{value_over_replacement:.2f} points of value over replacement. "
        f"The reliability multiplier is "
        f"{reliability_multiplier:.2f}, the workload bonus is "
        f"{workload_bonus:.2f}, and the elite-player premium is "
        f"{elite_player_premium:.2f}."
    )

    return {
        "trade_value": trade_value,
        "base_value": round(
            base_value,
            2,
        ),
        "replacement_level": round(
            replacement_level,
            2,
        ),
        "value_over_replacement": round(
            value_over_replacement,
            2,
        ),
        "reliability_multiplier": (
            reliability_multiplier
        ),
        "workload_bonus": workload_bonus,
        "elite_player_premium": (
            elite_player_premium
        ),
        "explanation": explanation,
    }


def build_trade_player_value(
    *,
    database: Session,
    player: Player,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
) -> dict:
    """Build one player's season summary and trade-value breakdown."""
    summary = build_player_season_summary(
        database=database,
        player=player,
        season=season,
        season_type=season_type,
        scoring_format=scoring_format,
    )

    value_details = (
        calculate_trade_value_from_summary(
            summary=summary,
            replacement_levels=(
                replacement_levels
            ),
        )
    )

    return {
        "player": summary,
        **value_details,
    }


def build_trade_side_result(
    player_values: list[dict],
) -> dict:
    """Aggregate all player values for one side of a trade."""
    total_value = round(
        sum(
            float(
                player["trade_value"]
            )
            for player in player_values
        ),
        2,
    )

    average_value = (
        round(
            total_value
            / len(player_values),
            2,
        )
        if player_values
        else 0.0
    )

    position_totals: defaultdict[
        str,
        float,
    ] = defaultdict(float)

    for item in player_values:
        position = (
            item["player"].get(
                "position"
            )
            or "UNKNOWN"
        ).upper()

        position_totals[position] += (
            float(
                item["trade_value"]
            )
        )

    return {
        "players": player_values,
        "total_value": total_value,
        "average_value": average_value,
        "position_totals": {
            position: round(
                value,
                2,
            )
            for position, value in sorted(
                position_totals.items()
            )
        },
    }


def calculate_fairness_score(
    team_a_value: float,
    team_b_value: float,
) -> float:
    """Return a fairness score between zero and one hundred."""
    highest_value = max(
        team_a_value,
        team_b_value,
    )

    if highest_value == 0:
        return 100.0

    difference = abs(
        team_a_value
        - team_b_value,
    )

    return round(
        max(
            0.0,
            100
            - (
                difference
                / highest_value
            )
            * 100,
        ),
        2,
    )


def determine_recommendation(
    value_difference: float,
    larger_total: float,
) -> tuple[str, str]:
    """Return a recommendation and winning side."""
    if larger_total == 0:
        return "FAIR", "EVEN"

    percentage_difference = (
        abs(value_difference)
        / larger_total
    )

    if percentage_difference <= 0.05:
        return "FAIR", "EVEN"

    if value_difference > 0:
        if percentage_difference >= 0.20:
            return (
                "STRONGLY_FAVOURS_TEAM_A",
                "TEAM_A",
            )

        return (
            "SLIGHTLY_FAVOURS_TEAM_A",
            "TEAM_A",
        )

    if percentage_difference >= 0.20:
        return (
            "STRONGLY_FAVOURS_TEAM_B",
            "TEAM_B",
        )

    return (
        "SLIGHTLY_FAVOURS_TEAM_B",
        "TEAM_B",
    )


def build_trade_summary(
    *,
    team_a_value: float,
    team_b_value: float,
    fairness_score: float,
    recommendation: str,
) -> str:
    """Build a plain-language trade recommendation."""
    if recommendation == "FAIR":
        return (
            "This trade is closely balanced. "
            f"Team A has a total value of {team_a_value:.2f}, "
            f"while Team B has a total value of {team_b_value:.2f}. "
            f"The fairness score is {fairness_score:.1f}."
        )

    favoured_side = (
        "Team A"
        if "TEAM_A" in recommendation
        else "Team B"
    )

    strength = (
        "strongly"
        if recommendation.startswith(
            "STRONGLY"
        )
        else "slightly"
    )

    return (
        f"This trade {strength} favours {favoured_side}. "
        f"Team A has a total value of {team_a_value:.2f}, "
        f"while Team B has a total value of {team_b_value:.2f}. "
        f"The fairness score is {fairness_score:.1f}."
    )