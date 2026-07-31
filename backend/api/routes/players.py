"""FastAPI routes for NFL players."""

from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from api.routes.analytics_helpers import (
    ScoringFormat,
    build_player_season_summary,
    require_player,
)
from models.player import Player
from schemas.analytics import PlayerComparisonResponse, PlayerSeasonSummary
from schemas.player import PaginatedPlayersResponse, PlayerResponse


router = APIRouter(
    prefix="/players",
    tags=["Players"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=PaginatedPlayersResponse)
def list_players(
    database: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    search: str | None = Query(default=None, min_length=1),
    team: str | None = Query(default=None),
    position: str | None = Query(default=None),
    status: str | None = Query(default=None),
    season: int | None = Query(
        default=2026,
        ge=1920,
        le=2100,
        description=(
            "Return players whose recorded NFL careers overlap this season. "
            "Set to null to include the full historical player database."
        ),
    ),
) -> PaginatedPlayersResponse:
    """Return a paginated and filterable list of NFL players."""
    filters = []

    if search:
        search_pattern = f"%{search.strip()}%"

        filters.append(
            or_(
                Player.display_name.ilike(search_pattern),
                Player.first_name.ilike(search_pattern),
                Player.last_name.ilike(search_pattern),
                Player.football_name.ilike(search_pattern),
            )
        )

    if team:
        filters.append(Player.latest_team == team.strip().upper())

    if position:
        filters.append(Player.position == position.strip().upper())

    if status:
        filters.append(Player.status.ilike(status.strip()))

    if season is not None:
        filters.append(
            or_(
                Player.rookie_season.is_(None),
                Player.rookie_season <= season,
            )
        )

        filters.append(
            or_(
                Player.last_season.is_(None),
                Player.last_season >= season,
            )
        )

    count_statement = select(func.count()).select_from(Player)

    if filters:
        count_statement = count_statement.where(*filters)

    total_players = database.scalar(count_statement) or 0
    total_pages = ceil(total_players / page_size) if total_players else 0
    offset = (page - 1) * page_size

    players_statement = (
        select(Player)
        .where(*filters)
        .order_by(
            Player.position,
            Player.display_name,
        )
        .offset(offset)
        .limit(page_size)
    )

    players = list(database.scalars(players_statement).all())

    return PaginatedPlayersResponse(
        page=page,
        page_size=page_size,
        total_players=total_players,
        total_pages=total_pages,
        players=players,
    )


@router.get("/compare", response_model=PlayerComparisonResponse)
def compare_players(
    database: DatabaseSession,
    player_id_1: str = Query(min_length=1),
    player_id_2: str = Query(min_length=1),
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
    scoring_format: ScoringFormat = Query(default="ppr"),
) -> PlayerComparisonResponse:
    """Compare two players' aggregated season fantasy production."""
    player_1 = require_player(database, player_id_1)
    player_2 = require_player(database, player_id_2)

    summary_1 = PlayerSeasonSummary(
        **build_player_season_summary(
            database=database,
            player=player_1,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )
    )
    summary_2 = PlayerSeasonSummary(
        **build_player_season_summary(
            database=database,
            player=player_2,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )
    )

    comparison_fields = [
        "games_played",
        "attempts",
        "completions",
        "passing_yards",
        "passing_tds",
        "passing_interceptions",
        "carries",
        "rushing_yards",
        "rushing_tds",
        "targets",
        "receptions",
        "receiving_yards",
        "receiving_tds",
        "total_fantasy_points",
        "fantasy_points_per_game",
    ]
    differences = {
        field: round(
            getattr(summary_1, field) - getattr(summary_2, field),
            2,
        )
        for field in comparison_fields
    }

    return PlayerComparisonResponse(
        season=season,
        season_type=summary_1.season_type,
        scoring_format=scoring_format,
        player_1=summary_1,
        player_2=summary_2,
        differences=differences,
    )


@router.get("/{gsis_id}", response_model=PlayerResponse)
def get_player(
    gsis_id: str,
    database: DatabaseSession,
) -> Player:
    """Return one NFL player using the player's GSIS identifier."""
    player = database.get(Player, gsis_id)

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    return player


@router.get(
    "/{gsis_id}/season-summary",
    response_model=PlayerSeasonSummary,
)
def get_player_season_summary(
    gsis_id: str,
    database: DatabaseSession,
    season: int = Query(default=2025, ge=1999, le=2100),
    season_type: str | None = Query(default=None),
    scoring_format: ScoringFormat = Query(default="ppr"),
) -> PlayerSeasonSummary:
    """Return a player's aggregated season fantasy production."""
    player = require_player(database, gsis_id)

    return PlayerSeasonSummary(
        **build_player_season_summary(
            database=database,
            player=player,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )
    )
