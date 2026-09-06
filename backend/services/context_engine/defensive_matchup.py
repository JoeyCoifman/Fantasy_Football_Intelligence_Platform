"""Opponent positional matchup analysis for Fantasy IQ."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    scoring_column,
)
from models.weekly_fantasy_stat import (
    WeeklyFantasyStat,
)


def normalize_position(
    position: str | None,
) -> str:
    normalized = (
        position or ""
    ).strip().upper()

    if normalized == "DEF":
        return "DST"

    return normalized


def classify_matchup(
    *,
    opponent_average: float,
    league_average: float,
) -> str:
    """Classify positional defensive matchup."""

    if league_average <= 0:
        return "unknown"

    ratio = (
        opponent_average
        / league_average
    )

    if ratio >= 1.20:
        return "excellent"

    if ratio >= 1.08:
        return "favorable"

    if ratio <= 0.80:
        return "very_difficult"

    if ratio <= 0.92:
        return "difficult"

    return "neutral"


def build_defensive_matchup_context(
    *,
    database: Session,
    opponent: str | None,
    position: str | None,
    season: int,
    week: int,
    scoring_format: ScoringFormat,
) -> dict:
    """
    Compare opponent fantasy points allowed at a position with league average.

    Only games before the requested week are used.
    """

    normalized_position = (
        normalize_position(
            position
        )
    )

    if (
        not opponent
        or not normalized_position
    ):
        return {
            "availability": "unavailable",
            "opponent": opponent,
            "position": normalized_position
            or None,
            "games_analyzed": 0,
            "opponent_points_allowed_per_game": None,
            "league_average_points_allowed": None,
            "difference_from_league_average": None,
            "matchup_rating": "unknown",
        }

    points_column = scoring_column(
        scoring_format
    )

    statement = (
        select(
            WeeklyFantasyStat.opponent_team,
            WeeklyFantasyStat.game_id,
            points_column,
        )
        .where(
            WeeklyFantasyStat.season
            == season,
            WeeklyFantasyStat.season_type
            == "REG",
            WeeklyFantasyStat.week
            < week,
            WeeklyFantasyStat.position.in_(
                (
                    normalized_position,
                    (
                        "DEF"
                        if normalized_position
                        == "DST"
                        else normalized_position
                    ),
                )
            ),
        )
    )

    rows = database.execute(
        statement
    ).all()

    by_defense_game: defaultdict[
        tuple[str, str],
        float,
    ] = defaultdict(float)

    for row in rows:
        if not row.opponent_team:
            continue

        key = (
            row.opponent_team,
            row.game_id,
        )

        by_defense_game[key] += float(
            row[2] or 0.0
        )

    if not by_defense_game:
        return {
            "availability": "unavailable",
            "opponent": opponent,
            "position": normalized_position,
            "games_analyzed": 0,
            "opponent_points_allowed_per_game": None,
            "league_average_points_allowed": None,
            "difference_from_league_average": None,
            "matchup_rating": "unknown",
        }

    defense_values: defaultdict[
        str,
        list[float],
    ] = defaultdict(list)

    for (
        defense,
        _,
    ), points in (
        by_defense_game.items()
    ):
        defense_values[
            defense
        ].append(
            points
        )

    defense_averages = {
        defense: (
            sum(values)
            / len(values)
        )
        for defense, values
        in defense_values.items()
        if values
    }

    opponent_average = (
        defense_averages.get(
            opponent
        )
    )

    if opponent_average is None:
        return {
            "availability": "partial",
            "opponent": opponent,
            "position": normalized_position,
            "games_analyzed": 0,
            "opponent_points_allowed_per_game": None,
            "league_average_points_allowed": None,
            "difference_from_league_average": None,
            "matchup_rating": "unknown",
        }

    league_average = (
        sum(
            defense_averages.values()
        )
        / len(
            defense_averages
        )
    )

    difference = (
        opponent_average
        - league_average
    )

    return {
        "availability": "available",
        "opponent": opponent,
        "position": normalized_position,
        "games_analyzed": len(
            defense_values[
                opponent
            ]
        ),
        "opponent_points_allowed_per_game": round(
            opponent_average,
            2,
        ),
        "league_average_points_allowed": round(
            league_average,
            2,
        ),
        "difference_from_league_average": round(
            difference,
            2,
        ),
        "matchup_rating": classify_matchup(
            opponent_average=(
                opponent_average
            ),
            league_average=(
                league_average
            ),
        ),
    }