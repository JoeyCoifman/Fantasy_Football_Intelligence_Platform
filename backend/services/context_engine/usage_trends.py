"""Recent player-usage analysis for Fantasy IQ."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    scoring_column,
)
from models.weekly_fantasy_stat import (
    WeeklyFantasyStat,
)


def average(
    values: list[float],
) -> float | None:
    """Return rounded average of values."""

    if not values:
        return None

    return round(
        sum(values)
        / len(values),
        2,
    )


def classify_trend(
    recent: float | None,
    previous: float | None,
    *,
    threshold: float = 0.10,
) -> str:
    """Classify directional movement."""

    if (
        recent is None
        or previous is None
    ):
        return "insufficient_data"

    if previous == 0:
        if recent > 0:
            return "up"

        return "stable"

    change = (
        recent - previous
    ) / abs(previous)

    if change >= threshold:
        return "up"

    if change <= -threshold:
        return "down"

    return "stable"


def build_usage_context(
    *,
    database: Session,
    player_id: str,
    season: int,
    week: int,
    scoring_format: ScoringFormat,
    lookback_games: int = 6,
) -> dict:
    """Build recent workload and production trends."""

    points_column = scoring_column(
        scoring_format
    )

    statement = (
        select(
            WeeklyFantasyStat,
            points_column.label(
                "selected_fantasy_points"
            ),
        )
        .where(
            WeeklyFantasyStat.player_id
            == player_id,
            WeeklyFantasyStat.season
            == season,
            WeeklyFantasyStat.season_type
            == "REG",
            WeeklyFantasyStat.week
            < week,
        )
        .order_by(
            WeeklyFantasyStat.week.desc()
        )
        .limit(
            lookback_games
        )
    )

    rows = list(
        database.execute(
            statement
        ).all()
    )

    if not rows:
        return {
            "availability": "unavailable",
            "games_analyzed": 0,
            "fantasy_points_per_game": None,
            "attempts_per_game": None,
            "carries_per_game": None,
            "targets_per_game": None,
            "receptions_per_game": None,
            "target_share": None,
            "air_yards_share": None,
            "wopr": None,
            "recent_three_game_ppg": None,
            "previous_three_game_ppg": None,
            "fantasy_trend": (
                "insufficient_data"
            ),
            "workload_trend": (
                "insufficient_data"
            ),
        }

    rows.reverse()

    stats = [
        row[0]
        for row in rows
    ]

    fantasy_points = [
        float(
            row.selected_fantasy_points
            or 0.0
        )
        for row in rows
    ]

    attempts = [
        float(
            stat.attempts or 0
        )
        for stat in stats
    ]

    carries = [
        float(
            stat.carries or 0
        )
        for stat in stats
    ]

    targets = [
        float(
            stat.targets or 0
        )
        for stat in stats
    ]

    receptions = [
        float(
            stat.receptions or 0
        )
        for stat in stats
    ]

    target_shares = [
        float(stat.target_share)
        for stat in stats
        if stat.target_share is not None
    ]

    air_yards_shares = [
        float(stat.air_yards_share)
        for stat in stats
        if stat.air_yards_share
        is not None
    ]

    wopr_values = [
        float(stat.wopr)
        for stat in stats
        if stat.wopr is not None
    ]

    recent_points = (
        fantasy_points[-3:]
    )

    previous_points = (
        fantasy_points[-6:-3]
    )

    workload = [
        attempts[index]
        + carries[index]
        + targets[index]
        for index
        in range(
            len(stats)
        )
    ]

    recent_workload = workload[-3:]
    previous_workload = workload[-6:-3]

    recent_ppg = average(
        recent_points
    )

    previous_ppg = average(
        previous_points
    )

    recent_workload_average = average(
        recent_workload
    )

    previous_workload_average = average(
        previous_workload
    )

    availability = (
        "available"
        if len(stats) >= 3
        else "partial"
    )

    return {
        "availability": availability,
        "games_analyzed": len(stats),
        "fantasy_points_per_game": (
            average(
                fantasy_points
            )
        ),
        "attempts_per_game": (
            average(
                attempts
            )
        ),
        "carries_per_game": (
            average(
                carries
            )
        ),
        "targets_per_game": (
            average(
                targets
            )
        ),
        "receptions_per_game": (
            average(
                receptions
            )
        ),
        "target_share": (
            average(
                target_shares
            )
        ),
        "air_yards_share": (
            average(
                air_yards_shares
            )
        ),
        "wopr": average(
            wopr_values
        ),
        "recent_three_game_ppg": (
            recent_ppg
        ),
        "previous_three_game_ppg": (
            previous_ppg
        ),
        "fantasy_trend": (
            classify_trend(
                recent_ppg,
                previous_ppg,
            )
        ),
        "workload_trend": (
            classify_trend(
                recent_workload_average,
                previous_workload_average,
            )
        ),
    }