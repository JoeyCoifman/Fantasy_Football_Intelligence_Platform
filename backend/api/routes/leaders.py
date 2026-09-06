"""FastAPI routes for fantasy football leaderboards."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    count_games,
    fantasy_points_per_game,
    int_value,
    normalize_team,
    require_team,
    rounded,
    rounded_average,
    rounded_rate,
    scoring_column,
    season_filters,
    sum_column,
)
from app.database import get_db
from models.player import Player
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.analytics import (
    FantasyLeaderboardEntry,
    PassingLeaderboardEntry,
    ReceivingLeaderboardEntry,
    RushingLeaderboardEntry,
    WeeklyLeaderboardEntry,
)
from services.bye_weeks import (
    build_team_bye_weeks,
)


router = APIRouter(
    prefix="/leaders",
    tags=["Leaders"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


def player_identity_columns():
    """Return reusable grouped player identity expressions."""
    position = func.coalesce(
        func.max(WeeklyFantasyStat.position),
        Player.position,
    ).label("position")
    team = func.max(WeeklyFantasyStat.team).label("team")

    return position, team


def validate_optional_team(database: Session, team: str | None) -> str | None:
    """Normalize and validate an optional team filter."""
    team_abbr = normalize_team(team)

    if team_abbr:
        require_team(database, team_abbr)

    return team_abbr


def base_leaderboard_statement(*columns):
    """Build the shared player-season aggregate statement."""
    position, team = player_identity_columns()

    return (
        select(
            WeeklyFantasyStat.player_id,
            Player.display_name,
            Player.headshot,
            position,
            team,
            count_games().label("games_played"),
            *columns,
        )
        .join(Player, WeeklyFantasyStat.player_id == Player.gsis_id)
        .group_by(
            WeeklyFantasyStat.player_id,
            Player.gsis_id,
            Player.display_name,
            Player.headshot,
            Player.position,
        )
    )


@router.get("/fantasy", response_model=list[FantasyLeaderboardEntry])
def get_fantasy_leaders(
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    scoring_format: ScoringFormat = Query(default="ppr"),
    position: str | None = Query(default=None),
    team: str | None = Query(default=None),
    season_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    minimum_games: int = Query(default=1, ge=0),
) -> list[FantasyLeaderboardEntry]:
    """Return season fantasy leaders ranked by total fantasy points."""
    team_abbr = validate_optional_team(database, team)
    total_points = sum_column(scoring_column(scoring_format)).label(
        "total_fantasy_points"
    )
    games_played = count_games()

    statement = base_leaderboard_statement(total_points).where(
        *season_filters(
            season=season,
            season_type=season_type,
            team=team_abbr,
            position=position,
        )
    )

    if minimum_games:
        statement = statement.having(games_played >= minimum_games)

    statement = statement.order_by(
        desc(total_points),
        Player.display_name,
    ).limit(limit)

    rows = database.execute(statement).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    return [
        FantasyLeaderboardEntry(
            rank=index,
            player_id=row.player_id,
            display_name=row.display_name,
            headshot=row.headshot,
            position=row.position,
            team=row.team,
            bye_week=bye_weeks.get(row.team or ""),
            games_played=int_value(row.games_played),
            total_fantasy_points=rounded(row.total_fantasy_points),
            fantasy_points_per_game=fantasy_points_per_game(
                row.total_fantasy_points,
                int_value(row.games_played),
            ),
        )
        for index, row in enumerate(rows, start=1)
    ]


@router.get("/passing", response_model=list[PassingLeaderboardEntry])
def get_passing_leaders(
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
    team: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    minimum_attempts: int = Query(default=1, ge=0),
) -> list[PassingLeaderboardEntry]:
    """Return season passing leaders ranked by passing yards."""
    team_abbr = validate_optional_team(database, team)
    attempts = sum_column(WeeklyFantasyStat.attempts).label("attempts")
    completions = sum_column(WeeklyFantasyStat.completions).label("completions")
    passing_yards = sum_column(WeeklyFantasyStat.passing_yards).label(
        "passing_yards"
    )
    passing_tds = sum_column(WeeklyFantasyStat.passing_tds).label("passing_tds")
    interceptions = sum_column(WeeklyFantasyStat.passing_interceptions).label(
        "passing_interceptions"
    )

    statement = base_leaderboard_statement(
        attempts,
        completions,
        passing_yards,
        passing_tds,
        interceptions,
    ).where(
        *season_filters(
            season=season,
            season_type=season_type,
            team=team_abbr,
        )
    )

    if minimum_attempts:
        statement = statement.having(attempts >= minimum_attempts)

    statement = statement.order_by(
        desc(passing_yards),
        desc(passing_tds),
        Player.display_name,
    ).limit(limit)

    rows = database.execute(statement).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    return [
        PassingLeaderboardEntry(
            rank=index,
            player_id=row.player_id,
            display_name=row.display_name,
            headshot=row.headshot,
            position=row.position,
            team=row.team,
            bye_week=bye_weeks.get(row.team or ""),
            games_played=int_value(row.games_played),
            attempts=int_value(row.attempts),
            completions=int_value(row.completions),
            passing_yards=rounded(row.passing_yards),
            passing_tds=int_value(row.passing_tds),
            passing_interceptions=int_value(row.passing_interceptions),
            completion_percentage=rounded_rate(
                row.completions,
                row.attempts,
            ),
            passing_fantasy_points=None,
        )
        for index, row in enumerate(rows, start=1)
    ]


@router.get("/rushing", response_model=list[RushingLeaderboardEntry])
def get_rushing_leaders(
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
    team: str | None = Query(default=None),
    position: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    minimum_carries: int = Query(default=1, ge=0),
) -> list[RushingLeaderboardEntry]:
    """Return season rushing leaders ranked by rushing yards."""
    team_abbr = validate_optional_team(database, team)
    carries = sum_column(WeeklyFantasyStat.carries).label("carries")
    rushing_yards = sum_column(WeeklyFantasyStat.rushing_yards).label(
        "rushing_yards"
    )
    rushing_tds = sum_column(WeeklyFantasyStat.rushing_tds).label("rushing_tds")

    statement = base_leaderboard_statement(
        carries,
        rushing_yards,
        rushing_tds,
    ).where(
        *season_filters(
            season=season,
            season_type=season_type,
            team=team_abbr,
            position=position,
        )
    )

    if minimum_carries:
        statement = statement.having(carries >= minimum_carries)

    statement = statement.order_by(
        desc(rushing_yards),
        desc(rushing_tds),
        Player.display_name,
    ).limit(limit)

    rows = database.execute(statement).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    return [
        RushingLeaderboardEntry(
            rank=index,
            player_id=row.player_id,
            display_name=row.display_name,
            headshot=row.headshot,
            position=row.position,
            team=row.team,
            bye_week=bye_weeks.get(row.team or ""),
            games_played=int_value(row.games_played),
            carries=int_value(row.carries),
            rushing_yards=rounded(row.rushing_yards),
            rushing_tds=int_value(row.rushing_tds),
            yards_per_carry=rounded_average(
                row.rushing_yards,
                row.carries,
            ),
        )
        for index, row in enumerate(rows, start=1)
    ]


@router.get("/receiving", response_model=list[ReceivingLeaderboardEntry])
def get_receiving_leaders(
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
    team: str | None = Query(default=None),
    position: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    minimum_targets: int = Query(default=1, ge=0),
) -> list[ReceivingLeaderboardEntry]:
    """Return season receiving leaders ranked by receiving yards."""
    team_abbr = validate_optional_team(database, team)
    targets = sum_column(WeeklyFantasyStat.targets).label("targets")
    receptions = sum_column(WeeklyFantasyStat.receptions).label("receptions")
    receiving_yards = sum_column(WeeklyFantasyStat.receiving_yards).label(
        "receiving_yards"
    )
    receiving_tds = sum_column(WeeklyFantasyStat.receiving_tds).label(
        "receiving_tds"
    )

    statement = base_leaderboard_statement(
        targets,
        receptions,
        receiving_yards,
        receiving_tds,
    ).where(
        *season_filters(
            season=season,
            season_type=season_type,
            team=team_abbr,
            position=position,
        )
    )

    if minimum_targets:
        statement = statement.having(targets >= minimum_targets)

    statement = statement.order_by(
        desc(receiving_yards),
        desc(receiving_tds),
        Player.display_name,
    ).limit(limit)

    rows = database.execute(statement).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    return [
        ReceivingLeaderboardEntry(
            rank=index,
            player_id=row.player_id,
            display_name=row.display_name,
            headshot=row.headshot,
            position=row.position,
            team=row.team,
            bye_week=bye_weeks.get(row.team or ""),
            games_played=int_value(row.games_played),
            targets=int_value(row.targets),
            receptions=int_value(row.receptions),
            receiving_yards=rounded(row.receiving_yards),
            receiving_tds=int_value(row.receiving_tds),
            catch_percentage=rounded_rate(
                row.receptions,
                row.targets,
            ),
            yards_per_reception=rounded_average(
                row.receiving_yards,
                row.receptions,
            ),
        )
        for index, row in enumerate(rows, start=1)
    ]


@router.get("/weekly", response_model=list[WeeklyLeaderboardEntry])
def get_weekly_leaders(
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    week: int | None = Query(default=None, ge=1, le=25),
    scoring_format: ScoringFormat = Query(default="ppr"),
    position: str | None = Query(default=None),
    team: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
) -> list[WeeklyLeaderboardEntry]:
    """Return ranked weekly fantasy performances."""
    team_abbr = validate_optional_team(database, team)
    points_column = scoring_column(scoring_format)
    fantasy_points = func.coalesce(points_column, 0).label("fantasy_points")

    filters = season_filters(
        season=season,
        team=team_abbr,
        position=position,
    )

    if week is not None:
        filters.append(WeeklyFantasyStat.week == week)

    statement = (
        select(
            WeeklyFantasyStat.player_id,
            Player.display_name,
            Player.headshot,
            WeeklyFantasyStat.position,
            WeeklyFantasyStat.team,
            WeeklyFantasyStat.opponent_team,
            WeeklyFantasyStat.season,
            WeeklyFantasyStat.week,
            WeeklyFantasyStat.season_type,
            fantasy_points,
            func.coalesce(WeeklyFantasyStat.passing_yards, 0).label(
                "passing_yards"
            ),
            func.coalesce(WeeklyFantasyStat.passing_tds, 0).label(
                "passing_tds"
            ),
            func.coalesce(WeeklyFantasyStat.rushing_yards, 0).label(
                "rushing_yards"
            ),
            func.coalesce(WeeklyFantasyStat.rushing_tds, 0).label(
                "rushing_tds"
            ),
            func.coalesce(WeeklyFantasyStat.receptions, 0).label("receptions"),
            func.coalesce(WeeklyFantasyStat.receiving_yards, 0).label(
                "receiving_yards"
            ),
            func.coalesce(WeeklyFantasyStat.receiving_tds, 0).label(
                "receiving_tds"
            ),
        )
        .join(Player, WeeklyFantasyStat.player_id == Player.gsis_id)
        .where(*filters)
        .order_by(
            desc(fantasy_points),
            WeeklyFantasyStat.week,
            Player.display_name,
        )
        .limit(limit)
    )

    rows = database.execute(statement).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    return [
        WeeklyLeaderboardEntry(
            rank=index,
            player_id=row.player_id,
            display_name=row.display_name,
            headshot=row.headshot,
            position=row.position,
            team=row.team,
            bye_week=bye_weeks.get(row.team or ""),
            opponent_team=row.opponent_team,
            season=row.season,
            week=row.week,
            season_type=row.season_type,
            fantasy_points=rounded(row.fantasy_points),
            passing_yards=rounded(row.passing_yards),
            passing_tds=int_value(row.passing_tds),
            rushing_yards=rounded(row.rushing_yards),
            rushing_tds=int_value(row.rushing_tds),
            receptions=int_value(row.receptions),
            receiving_yards=rounded(row.receiving_yards),
            receiving_tds=int_value(row.receiving_tds),
        )
        for index, row in enumerate(rows, start=1)
    ]
