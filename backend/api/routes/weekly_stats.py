"""FastAPI routes for weekly fantasy statistics."""

from math import ceil
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from models.player import Player
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.weekly_stat import (
    PaginatedWeeklyStatsResponse,
    PlayerWeeklyStatsResponse,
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