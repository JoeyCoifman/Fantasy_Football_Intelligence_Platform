"""Reusable fantasy-league analytics for Fantasy IQ."""

from __future__ import annotations

from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import ScoringFormat
from models.fantasy_league import FantasyLeague
from models.fantasy_team import FantasyTeam
from services.analytics_engine.constants import (
    SUPPORTED_FANTASY_POSITIONS,
)
from services.analytics_engine.shared_types import (
    LeaguePositionLeader,
    LeagueTeamRanking,
)
from services.analytics_engine.team_metrics import (
    build_team_metrics,
)


POWER_RANKING_POINTS_WEIGHT = 0.60
POWER_RANKING_BALANCE_WEIGHT = 0.20
POWER_RANKING_DEPTH_WEIGHT = 0.10
POWER_RANKING_COMPLETION_WEIGHT = 0.10


def calculate_normalized_score(
    *,
    value: float,
    highest_value: float,
) -> float:
    """Normalize a value onto a zero-to-100 scale."""
    safe_value = max(
        float(value),
        0.0,
    )

    safe_highest_value = max(
        float(highest_value),
        0.0,
    )

    if safe_highest_value == 0:
        return 0.0

    return round(
        min(
            safe_value
            / safe_highest_value
            * 100,
            100.0,
        ),
        2,
    )


def calculate_league_power_score(
    *,
    estimated_points_score: float,
    roster_balance_score: float,
    bench_depth_score: float,
    roster_completion_percentage: float,
) -> float:
    """Calculate one transparent league power-ranking score."""
    power_score = (
        max(
            float(estimated_points_score),
            0.0,
        )
        * POWER_RANKING_POINTS_WEIGHT
        + max(
            float(roster_balance_score),
            0.0,
        )
        * POWER_RANKING_BALANCE_WEIGHT
        + max(
            float(bench_depth_score),
            0.0,
        )
        * POWER_RANKING_DEPTH_WEIGHT
        + max(
            float(roster_completion_percentage),
            0.0,
        )
        * POWER_RANKING_COMPLETION_WEIGHT
    )

    return round(
        min(
            max(
                power_score,
                0.0,
            ),
            100.0,
        ),
        2,
    )


def build_position_leaders(
    team_metrics: list[dict[str, Any]],
) -> dict[str, LeaguePositionLeader | None]:
    """Return the strongest fantasy team at every position."""
    position_leaders: dict[
        str,
        LeaguePositionLeader | None,
    ] = {}

    for position in SUPPORTED_FANTASY_POSITIONS:
        eligible_teams = [
            team
            for team in team_metrics
            if float(
                team.get(
                    "position_strengths",
                    {},
                ).get(
                    position,
                    0.0,
                )
            )
            > 0
        ]

        if not eligible_teams:
            position_leaders[position] = None
            continue

        strongest_team = max(
            eligible_teams,
            key=lambda item: float(
                item.get(
                    "position_strengths",
                    {},
                ).get(
                    position,
                    0.0,
                )
            ),
        )

        position_leaders[position] = {
            "position": position,
            "team_id": int(
                strongest_team["team_id"]
            ),
            "team_name": str(
                strongest_team["team_name"]
            ),
            "strength_score": round(
                float(
                    strongest_team[
                        "position_strengths"
                    ].get(
                        position,
                        0.0,
                    )
                ),
                2,
            ),
        }

    return position_leaders


def build_league_metrics(
    *,
    database: Session,
    league_id: int,
    season: int | None = None,
    season_type: str | None = "REG",
    scoring_format: ScoringFormat | None = None,
) -> dict[str, Any]:
    """Build complete analytics for one fantasy league."""
    fantasy_league = database.get(
        FantasyLeague,
        league_id,
    )

    if fantasy_league is None:
        raise ValueError(
            f"Fantasy league {league_id} was not found."
        )

    selected_season = (
        int(season)
        if season is not None
        else int(fantasy_league.season)
    )

    selected_scoring_format: ScoringFormat = (
        scoring_format
        if scoring_format is not None
        else fantasy_league.scoring_format
    )

    team_statement = (
        select(FantasyTeam)
        .where(
            FantasyTeam.league_id
            == league_id
        )
        .order_by(
            FantasyTeam.name,
            FantasyTeam.id,
        )
    )

    fantasy_teams = list(
        database.scalars(
            team_statement
        ).all()
    )

    team_results: list[
        dict[str, Any]
    ] = []

    for fantasy_team in fantasy_teams:
        team_results.append(
            build_team_metrics(
                database=database,
                team_id=fantasy_team.id,
                season=selected_season,
                season_type=season_type,
                scoring_format=(
                    selected_scoring_format
                ),
            )
        )

    highest_estimated_points = max(
        (
            float(
                team.get(
                    "total_estimated_points",
                    0.0,
                )
            )
            for team in team_results
        ),
        default=0.0,
    )

    ranked_teams: list[
        dict[str, Any]
    ] = []

    for team in team_results:
        completion = team.get(
            "starter_completion",
            {},
        )

        estimated_points_score = (
            calculate_normalized_score(
                value=float(
                    team.get(
                        "total_estimated_points",
                        0.0,
                    )
                ),
                highest_value=(
                    highest_estimated_points
                ),
            )
        )

        power_score = (
            calculate_league_power_score(
                estimated_points_score=(
                    estimated_points_score
                ),
                roster_balance_score=float(
                    team.get(
                        "roster_balance_score",
                        0.0,
                    )
                ),
                bench_depth_score=float(
                    team.get(
                        "bench_depth_score",
                        0.0,
                    )
                ),
                roster_completion_percentage=float(
                    completion.get(
                        "completion_percentage",
                        0.0,
                    )
                ),
            )
        )

        ranked_teams.append(
            {
                **team,
                "estimated_points_score": (
                    estimated_points_score
                ),
                "power_score": power_score,
            }
        )

    ranked_teams.sort(
        key=lambda item: (
            float(
                item.get(
                    "power_score",
                    0.0,
                )
            ),
            float(
                item.get(
                    "total_estimated_points",
                    0.0,
                )
            ),
            str(
                item.get(
                    "team_name",
                    "",
                )
            ),
        ),
        reverse=True,
    )

    power_rankings: list[
        LeagueTeamRanking
    ] = []

    for rank, team in enumerate(
        ranked_teams,
        start=1,
    ):
        completion = team.get(
            "starter_completion",
            {},
        )

        power_rankings.append(
            {
                "rank": rank,
                "team_id": int(
                    team["team_id"]
                ),
                "team_name": str(
                    team["team_name"]
                ),
                "total_players": int(
                    team.get(
                        "total_players",
                        0,
                    )
                ),
                "starter_count": int(
                    team.get(
                        "starter_count",
                        0,
                    )
                ),
                "bench_count": int(
                    team.get(
                        "bench_count",
                        0,
                    )
                ),
                "starter_estimated_points": round(
                    float(
                        team.get(
                            "starter_estimated_points",
                            0.0,
                        )
                    ),
                    2,
                ),
                "bench_estimated_points": round(
                    float(
                        team.get(
                            "bench_estimated_points",
                            0.0,
                        )
                    ),
                    2,
                ),
                "total_estimated_points": round(
                    float(
                        team.get(
                            "total_estimated_points",
                            0.0,
                        )
                    ),
                    2,
                ),
                "roster_balance_score": round(
                    float(
                        team.get(
                            "roster_balance_score",
                            0.0,
                        )
                    ),
                    2,
                ),
                "bench_depth_score": round(
                    float(
                        team.get(
                            "bench_depth_score",
                            0.0,
                        )
                    ),
                    2,
                ),
                "strongest_position": (
                    team.get(
                        "strongest_position"
                    )
                ),
                "weakest_position": (
                    team.get(
                        "weakest_position"
                    )
                ),
                "roster_completion_percentage": round(
                    float(
                        completion.get(
                            "completion_percentage",
                            0.0,
                        )
                    ),
                    2,
                ),
            }
        )

    estimated_point_values = [
        float(
            team.get(
                "total_estimated_points",
                0.0,
            )
        )
        for team in team_results
    ]

    balance_values = [
        float(
            team.get(
                "roster_balance_score",
                0.0,
            )
        )
        for team in team_results
    ]

    depth_values = [
        float(
            team.get(
                "bench_depth_score",
                0.0,
            )
        )
        for team in team_results
    ]

    position_leaders = (
        build_position_leaders(
            team_results,
        )
    )

    return {
        "league_id": fantasy_league.id,
        "league_name": fantasy_league.name,
        "season": selected_season,
        "season_type": season_type,
        "scoring_format": (
            selected_scoring_format
        ),
        "provider": (
            fantasy_league.provider
        ),
        "team_count": len(
            fantasy_teams
        ),
        "average_estimated_points": round(
            mean(
                estimated_point_values
            )
            if estimated_point_values
            else 0.0,
            2,
        ),
        "average_roster_balance_score": round(
            mean(balance_values)
            if balance_values
            else 0.0,
            2,
        ),
        "average_bench_depth_score": round(
            mean(depth_values)
            if depth_values
            else 0.0,
            2,
        ),
        "highest_estimated_points": round(
            highest_estimated_points,
            2,
        ),
        "position_leaders": (
            position_leaders
        ),
        "power_rankings": (
            power_rankings
        ),
        "teams": ranked_teams,
    }