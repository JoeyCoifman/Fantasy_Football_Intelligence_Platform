"""FastAPI routes for NFL teams."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    int_value,
    normalize_filter,
    require_team,
    rounded,
    season_filters,
    sum_column,
)
from api.routes.leaders import (
    get_fantasy_leaders,
    get_passing_leaders,
    get_receiving_leaders,
    get_rushing_leaders,
)
from app.database import get_db
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.analytics import TeamFantasySummaryResponse, TeamFantasyTotals
from schemas.team import TeamResponse


router = APIRouter(
    prefix="/teams",
    tags=["Teams"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[TeamResponse])
def list_teams(
    database: DatabaseSession,
    conference: str | None = Query(default=None),
    division: str | None = Query(default=None),
) -> list[Team]:
    """Return all NFL teams, with optional conference and division filters."""
    statement = select(Team)

    if conference:
        statement = statement.where(
            Team.team_conf.ilike(conference)
        )

    if division:
        statement = statement.where(
            Team.team_division.ilike(division)
        )

    statement = statement.order_by(Team.team_name)

    return list(database.scalars(statement).all())


@router.get("/{team_abbr}", response_model=TeamResponse)
def get_team(
    team_abbr: str,
    database: DatabaseSession,
) -> Team:
    """Return one team using its abbreviation."""
    team = database.get(Team, team_abbr.upper())

    if team is None:
        raise HTTPException(
            status_code=404,
            detail="Team not found.",
        )

    return team


@router.get(
    "/{team_abbr}/fantasy-summary",
    response_model=TeamFantasySummaryResponse,
)
def get_team_fantasy_summary(
    team_abbr: str,
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
) -> TeamFantasySummaryResponse:
    """Return aggregate fantasy production for one team."""
    team = require_team(database, team_abbr.upper())
    filters = season_filters(
        season=season,
        season_type=season_type,
        team=team.team_abbr,
    )

    statement = select(
        sum_column(WeeklyFantasyStat.fantasy_points).label(
            "total_fantasy_points"
        ),
        sum_column(WeeklyFantasyStat.fantasy_points_ppr).label(
            "total_fantasy_points_ppr"
        ),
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
    ).where(*filters)

    row = database.execute(statement).one()
    player_games = database.scalar(
        select(func.count())
        .select_from(WeeklyFantasyStat)
        .where(*filters)
    )

    totals = TeamFantasyTotals(
        team=team.team_abbr,
        season=season,
        season_type=normalize_filter(season_type),
        player_games=int_value(player_games),
        total_fantasy_points=rounded(row.total_fantasy_points),
        total_fantasy_points_ppr=rounded(row.total_fantasy_points_ppr),
        attempts=int_value(row.attempts),
        completions=int_value(row.completions),
        passing_yards=rounded(row.passing_yards),
        passing_tds=int_value(row.passing_tds),
        passing_interceptions=int_value(row.passing_interceptions),
        carries=int_value(row.carries),
        rushing_yards=rounded(row.rushing_yards),
        rushing_tds=int_value(row.rushing_tds),
        targets=int_value(row.targets),
        receptions=int_value(row.receptions),
        receiving_yards=rounded(row.receiving_yards),
        receiving_tds=int_value(row.receiving_tds),
    )

    return TeamFantasySummaryResponse(
        team=team.team_abbr,
        season=season,
        season_type=normalize_filter(season_type),
        totals=totals,
        top_fantasy_scorers=get_fantasy_leaders(
            database=database,
            season=season,
            scoring_format="ppr",
            position=None,
            team=team.team_abbr,
            season_type=season_type,
            limit=5,
            minimum_games=1,
        ),
        passing_leaders=get_passing_leaders(
            database=database,
            season=season,
            season_type=season_type,
            team=team.team_abbr,
            limit=5,
            minimum_attempts=1,
        ),
        rushing_leaders=get_rushing_leaders(
            database=database,
            season=season,
            season_type=season_type,
            team=team.team_abbr,
            position=None,
            limit=5,
            minimum_carries=1,
        ),
        receiving_leaders=get_receiving_leaders(
            database=database,
            season=season,
            season_type=season_type,
            team=team.team_abbr,
            position=None,
            limit=5,
            minimum_targets=1,
        ),
    )
