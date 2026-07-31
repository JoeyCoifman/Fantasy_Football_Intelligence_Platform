"""FastAPI routes for NFL games."""

from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from models.game import Game
from schemas.game import GameResponse, PaginatedGamesResponse


router = APIRouter(
    prefix="/games",
    tags=["Games"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=PaginatedGamesResponse)
def list_games(
    database: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    season: int | None = Query(default=2026, ge=1920, le=2100),
    week: int | None = Query(default=None, ge=1, le=25),
    team: str | None = Query(default=None),
    game_type: str | None = Query(default=None),
    completed_only: bool = Query(default=False),
) -> PaginatedGamesResponse:
    """Return a paginated and filterable collection of NFL games."""
    filters = []

    if season is not None:
        filters.append(Game.season == season)

    if week is not None:
        filters.append(Game.week == week)

    if team:
        team_abbr = team.strip().upper()

        filters.append(
            or_(
                Game.away_team == team_abbr,
                Game.home_team == team_abbr,
            )
        )

    if game_type:
        filters.append(Game.game_type == game_type.strip().upper())

    if completed_only:
        filters.append(Game.home_score.is_not(None))
        filters.append(Game.away_score.is_not(None))

    count_statement = select(func.count()).select_from(Game)

    if filters:
        count_statement = count_statement.where(*filters)

    total_games = database.scalar(count_statement) or 0
    total_pages = ceil(total_games / page_size) if total_games else 0
    offset = (page - 1) * page_size

    games_statement = (
        select(Game)
        .where(*filters)
        .order_by(
            Game.season.desc(),
            Game.week,
            Game.gameday,
            Game.gametime,
        )
        .offset(offset)
        .limit(page_size)
    )

    games = list(database.scalars(games_statement).all())

    return PaginatedGamesResponse(
        page=page,
        page_size=page_size,
        total_games=total_games,
        total_pages=total_pages,
        games=games,
    )


@router.get("/{game_id}", response_model=GameResponse)
def get_game(
    game_id: str,
    database: DatabaseSession,
) -> Game:
    """Return one NFL game by its game identifier."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    return game