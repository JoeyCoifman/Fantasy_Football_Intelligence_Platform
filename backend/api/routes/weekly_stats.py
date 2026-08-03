"""FastAPI routes for weekly fantasy statistics."""

from math import ceil
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.weekly_stat import (
    PaginatedWeeklyStatsResponse,
    PlayerWeeklyStatsResponse,
    WeeklyFantasyStatResponse,
)


router = APIRouter(
    tags=["Weekly Stats"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]

SortField = Literal[
    "week",
    "fantasy_points",
    "fantasy_points_ppr",
    "passing_yards",
    "rushing_yards",
    "receiving_yards",
    "targets",
    "carries",
]

SORT_COLUMNS = {
    "week": WeeklyFantasyStat.week,
    "fantasy_points": WeeklyFantasyStat.fantasy_points,
    "fantasy_points_ppr": WeeklyFantasyStat.fantasy_points_ppr,
    "passing_yards": WeeklyFantasyStat.passing_yards,
    "rushing_yards": WeeklyFantasyStat.rushing_yards,
    "receiving_yards": WeeklyFantasyStat.receiving_yards,
    "targets": WeeklyFantasyStat.targets,
    "carries": WeeklyFantasyStat.carries,
}


@router.get(
    "/weekly-stats",
    response_model=PaginatedWeeklyStatsResponse,
)
def list_weekly_stats(
    database: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    season: int | None = Query(default=2025, ge=1999, le=2100),
    week: int | None = Query(default=None, ge=1, le=25),
    player_id: str | None = Query(default=None),
    team: str | None = Query(default=None),
    position: str | None = Query(default=None),
    season_type: str | None = Query(default=None),
    sort_by: SortField = Query(default="fantasy_points_ppr"),
    descending: bool = Query(default=True),
) -> PaginatedWeeklyStatsResponse:
    """Return paginated and filterable weekly fantasy statistics."""
    filters = []

    if season is not None:
        filters.append(WeeklyFantasyStat.season == season)

    if week is not None:
        filters.append(WeeklyFantasyStat.week == week)

    if player_id:
        filters.append(
            WeeklyFantasyStat.player_id == player_id.strip()
        )

    if team:
        filters.append(
            WeeklyFantasyStat.team == team.strip().upper()
        )

    if position:
        filters.append(
            WeeklyFantasyStat.position == position.strip().upper()
        )

    if season_type:
        filters.append(
            WeeklyFantasyStat.season_type
            == season_type.strip().upper()
        )

    count_statement = (
        select(func.count())
        .select_from(WeeklyFantasyStat)
    )

    if filters:
        count_statement = count_statement.where(*filters)

    total_records = database.scalar(count_statement) or 0
    total_pages = (
        ceil(total_records / page_size)
        if total_records
        else 0
    )

    offset = (page - 1) * page_size
    sort_column = SORT_COLUMNS[sort_by]
    sort_expression = (
        desc(sort_column)
        if descending
        else asc(sort_column)
    )

    records_statement = (
        select(WeeklyFantasyStat)
        .where(*filters)
        .order_by(
            sort_expression,
            WeeklyFantasyStat.player_id,
        )
        .offset(offset)
        .limit(page_size)
    )

    records = list(
        database.scalars(records_statement).all()
    )

    return PaginatedWeeklyStatsResponse(
        page=page,
        page_size=page_size,
        total_records=total_records,
        total_pages=total_pages,
        records=records,
    )


@router.get(
    "/players/{gsis_id}/weekly-stats",
    response_model=PlayerWeeklyStatsResponse,
)
def get_player_weekly_stats(
    gsis_id: str,
    database: DatabaseSession,
    season: int | None = Query(
        default=2025,
        ge=1999,
        le=2100,
    ),
) -> PlayerWeeklyStatsResponse:
    """Return weekly fantasy statistics for one player."""
    team_defense_abbr = parse_team_defense_id(gsis_id)

    if team_defense_abbr:
        team = database.get(Team, team_defense_abbr)

        if team is None:
            raise HTTPException(
                status_code=404,
                detail="Team defense not found.",
            )

        records = build_team_defense_weekly_stats(
            database=database,
            team_abbr=team_defense_abbr,
            season=season,
        )

        return PlayerWeeklyStatsResponse(
            player_id=gsis_id,
            season=season,
            total_records=len(records),
            records=records,
        )

    player = database.get(Player, gsis_id)

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    filters = [
        WeeklyFantasyStat.player_id == gsis_id,
    ]

    if season is not None:
        filters.append(
            WeeklyFantasyStat.season == season
        )

    statement = (
        select(WeeklyFantasyStat)
        .where(*filters)
        .order_by(
            WeeklyFantasyStat.season,
            WeeklyFantasyStat.week,
        )
    )

    records = list(database.scalars(statement).all())

    return PlayerWeeklyStatsResponse(
        player_id=gsis_id,
        season=season,
        total_records=len(records),
        records=records,
    )


def build_team_defense_weekly_stats(
    *,
    database: Session,
    team_abbr: str,
    season: int | None,
) -> list[WeeklyFantasyStatResponse]:
    """Aggregate weekly opponent production allowed by a team defense."""
    filters = [
        WeeklyFantasyStat.opponent_team == team_abbr,
    ]

    if season is not None:
        filters.append(
            WeeklyFantasyStat.season == season
        )

    statement = (
        select(
            WeeklyFantasyStat.game_id.label("game_id"),
            WeeklyFantasyStat.season.label("season"),
            WeeklyFantasyStat.week.label("week"),
            WeeklyFantasyStat.season_type.label("season_type"),
            WeeklyFantasyStat.team.label("offense_team"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.attempts),
                0,
            ).label("attempts"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.completions),
                0,
            ).label("completions"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.passing_yards),
                0,
            ).label("passing_yards"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.passing_tds),
                0,
            ).label("passing_tds"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.passing_interceptions),
                0,
            ).label("passing_interceptions"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.carries),
                0,
            ).label("carries"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.rushing_yards),
                0,
            ).label("rushing_yards"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.rushing_tds),
                0,
            ).label("rushing_tds"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.targets),
                0,
            ).label("targets"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.receptions),
                0,
            ).label("receptions"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.receiving_yards),
                0,
            ).label("receiving_yards"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.receiving_tds),
                0,
            ).label("receiving_tds"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.fantasy_points),
                0,
            ).label("fantasy_points"),
            func.coalesce(
                func.sum(WeeklyFantasyStat.fantasy_points_ppr),
                0,
            ).label("fantasy_points_ppr"),
        )
        .where(*filters)
        .group_by(
            WeeklyFantasyStat.game_id,
            WeeklyFantasyStat.season,
            WeeklyFantasyStat.week,
            WeeklyFantasyStat.season_type,
            WeeklyFantasyStat.team,
        )
        .order_by(
            WeeklyFantasyStat.season,
            WeeklyFantasyStat.week,
        )
    )

    rows = database.execute(statement).all()

    return [
        WeeklyFantasyStatResponse(
            weekly_stat_id=-(index + 1),
            player_id=f"TEAM-DEF-{team_abbr}",
            game_id=row.game_id,
            season=row.season,
            week=row.week,
            season_type=row.season_type,
            team=team_abbr,
            opponent_team=row.offense_team,
            position="DST",
            attempts=int(row.attempts or 0),
            completions=int(row.completions or 0),
            passing_yards=float(row.passing_yards or 0),
            passing_tds=int(row.passing_tds or 0),
            passing_interceptions=int(row.passing_interceptions or 0),
            carries=int(row.carries or 0),
            rushing_yards=float(row.rushing_yards or 0),
            rushing_tds=int(row.rushing_tds or 0),
            targets=int(row.targets or 0),
            receptions=int(row.receptions or 0),
            receiving_yards=float(row.receiving_yards or 0),
            receiving_tds=int(row.receiving_tds or 0),
            fantasy_points=float(row.fantasy_points or 0),
            fantasy_points_ppr=float(row.fantasy_points_ppr or 0),
        )
        for index, row in enumerate(rows)
    ]


def parse_team_defense_id(gsis_id: str) -> str | None:
    """Return the team abbreviation from a synthetic team-defense ID."""
    normalized_id = gsis_id.strip().upper()

    if not normalized_id.startswith("TEAM-DEF-"):
        return None

    team_abbr = normalized_id.replace(
        "TEAM-DEF-",
        "",
        1,
    )

    return team_abbr or None
