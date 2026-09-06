"""Shared helpers for read-only fantasy analytics routes."""

from typing import Literal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from services.bye_weeks import (
    build_team_bye_weeks,
)


ScoringFormat = Literal["standard", "half_ppr", "ppr"]


def normalize_team(team: str | None) -> str | None:
    """Normalize an optional team abbreviation."""
    if not team:
        return None

    return team.strip().upper()


def normalize_filter(value: str | None) -> str | None:
    """Normalize an optional exact-match text filter."""
    if not value:
        return None

    return value.strip().upper()


def require_team(database: Session, team_abbr: str) -> Team:
    """Return a team or raise a 404."""
    normalized_team = normalize_team(team_abbr)
    team = database.get(Team, normalized_team) if normalized_team else None

    if team is None:
        raise HTTPException(
            status_code=404,
            detail="Team not found.",
        )

    return team


def require_player(database: Session, player_id: str) -> Player:
    """Return a player or raise a 404."""
    normalized_player_id = player_id.strip()
    player = database.get(Player, normalized_player_id)

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    return player


def scoring_column(scoring_format: ScoringFormat):
    """Return the stored fantasy points column for a scoring format."""
    if scoring_format == "standard":
        return func.coalesce(
            WeeklyFantasyStat.fantasy_points,
            WeeklyFantasyStat.fantasy_points_ppr,
            0,
        )

    return func.coalesce(
        WeeklyFantasyStat.fantasy_points_ppr,
        WeeklyFantasyStat.fantasy_points,
        0,
    )


def sum_column(column):
    """Build a nullable-safe SQL sum expression."""
    return func.coalesce(func.sum(column), 0)


def count_games():
    """Build a distinct game count expression."""
    return func.count(func.distinct(WeeklyFantasyStat.game_id))


def season_filters(
    season: int,
    season_type: str | None = None,
    team: str | None = None,
    position: str | None = None,
):
    """Build common filters for weekly stat aggregate queries."""
    filters = [WeeklyFantasyStat.season == season]

    normalized_season_type = normalize_filter(season_type)
    normalized_team = normalize_team(team)
    normalized_position = normalize_filter(position)

    if normalized_season_type:
        filters.append(WeeklyFantasyStat.season_type == normalized_season_type)

    if normalized_team:
        filters.append(WeeklyFantasyStat.team == normalized_team)

    if normalized_position:
        filters.append(WeeklyFantasyStat.position == normalized_position)

    return filters


def rounded(value, places: int = 2) -> float:
    """Round nullable database values consistently for API responses."""
    return round(float(value or 0), places)


def rounded_rate(numerator, denominator) -> float | None:
    """Return a rounded percentage or None when the denominator is zero."""
    denominator_value = float(denominator or 0)

    if denominator_value == 0:
        return None

    return round((float(numerator or 0) / denominator_value) * 100, 2)


def rounded_average(numerator, denominator) -> float | None:
    """Return a rounded average or None when the denominator is zero."""
    denominator_value = float(denominator or 0)

    if denominator_value == 0:
        return None

    return round(float(numerator or 0) / denominator_value, 2)


def int_value(value) -> int:
    """Coerce nullable database values to integers."""
    return int(value or 0)


def fantasy_points_per_game(points, games_played: int) -> float:
    """
    Calculate rounded fantasy points per game.

    Deprecated compatibility wrapper: the Analytics Engine now owns this
    shared calculation.
    """
    from services.analytics_engine.player_metrics import (
        calculate_fantasy_points_per_game as analytics_calculate_fantasy_points_per_game,
    )

    return analytics_calculate_fantasy_points_per_game(
        total_fantasy_points=float(
            points or 0,
        ),
        games_played=games_played,
    )


def fetch_player_teams(
    database: Session,
    player_id: str,
    season: int,
    season_type: str | None,
) -> list[str]:
    """Return distinct teams represented in a player's weekly rows."""
    filters = season_filters(
        season=season,
        season_type=season_type,
    )
    filters.append(WeeklyFantasyStat.player_id == player_id)
    filters.append(WeeklyFantasyStat.team.is_not(None))

    statement = (
        select(WeeklyFantasyStat.team)
        .where(*filters)
        .distinct()
        .order_by(WeeklyFantasyStat.team)
    )

    return list(database.scalars(statement).all())


def build_player_season_summary(
    database: Session,
    player: Player,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
) -> dict:
    """Aggregate one player's season fantasy statistics."""
    points_column = scoring_column(scoring_format)
    filters = season_filters(
        season=season,
        season_type=season_type,
    )
    filters.append(WeeklyFantasyStat.player_id == player.gsis_id)

    statement = select(
        count_games().label("games_played"),
        sum_column(WeeklyFantasyStat.attempts).label("attempts"),
        sum_column(WeeklyFantasyStat.completions).label("completions"),
        sum_column(WeeklyFantasyStat.passing_yards).label("passing_yards"),
        sum_column(WeeklyFantasyStat.passing_tds).label("passing_tds"),
        sum_column(WeeklyFantasyStat.passing_interceptions).label(
            "passing_interceptions"
        ),
        sum_column(WeeklyFantasyStat.carries).label("carries"),
        sum_column(WeeklyFantasyStat.rushing_yards).label("rushing_yards"),
        sum_column(WeeklyFantasyStat.rushing_tds).label("rushing_tds"),
        sum_column(WeeklyFantasyStat.targets).label("targets"),
        sum_column(WeeklyFantasyStat.receptions).label("receptions"),
        sum_column(WeeklyFantasyStat.receiving_yards).label("receiving_yards"),
        sum_column(WeeklyFantasyStat.receiving_tds).label("receiving_tds"),
        sum_column(points_column).label("total_fantasy_points"),
    ).where(*filters)

    row = database.execute(statement).one()
    games_played = int_value(row.games_played)
    total_fantasy_points = rounded(row.total_fantasy_points)

    return {
        "player_id": player.gsis_id,
        "display_name": player.display_name,
        "position": player.position,
        "latest_team": player.latest_team,
        "bye_week": build_team_bye_weeks(
            database=database,
            season=season,
        ).get(player.latest_team or ""),
        "teams": fetch_player_teams(
            database=database,
            player_id=player.gsis_id,
            season=season,
            season_type=season_type,
        ),
        "season": season,
        "season_type": normalize_filter(season_type),
        "scoring_format": scoring_format,
        "games_played": games_played,
        "attempts": int_value(row.attempts),
        "completions": int_value(row.completions),
        "passing_yards": rounded(row.passing_yards),
        "passing_tds": int_value(row.passing_tds),
        "passing_interceptions": int_value(row.passing_interceptions),
        "carries": int_value(row.carries),
        "rushing_yards": rounded(row.rushing_yards),
        "rushing_tds": int_value(row.rushing_tds),
        "targets": int_value(row.targets),
        "receptions": int_value(row.receptions),
        "receiving_yards": rounded(row.receiving_yards),
        "receiving_tds": int_value(row.receiving_tds),
        "total_fantasy_points": total_fantasy_points,
        "fantasy_points_per_game": fantasy_points_per_game(
            row.total_fantasy_points,
            games_played,
        ),
    }
