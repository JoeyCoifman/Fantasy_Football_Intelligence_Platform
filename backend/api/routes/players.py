"""FastAPI routes for NFL players."""

from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    build_player_season_summary,
    require_player,
)
from app.database import get_db
from models.player import Player
from models.team import Team
from schemas.analytics import PlayerComparisonResponse, PlayerSeasonSummary
from schemas.player import PaginatedPlayersResponse, PlayerResponse
from services.player_injuries import attach_player_injuries
from services.bye_weeks import (
    build_team_bye_weeks,
)


router = APIRouter(
    prefix="/players",
    tags=["Players"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]

LEGACY_TEAM_ABBREVIATIONS = {
    "LA",
    "OAK",
    "SD",
    "STL",
}

TEAM_SEARCH_ALIASES: dict[str, tuple[str, ...]] = {
    "KC": ("cheifs", "cheifs defense"),
}


@router.get("", response_model=PaginatedPlayersResponse)
def list_players(
    database: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    search: str | None = Query(default=None, min_length=1),
    team: str | None = Query(default=None),
    position: str | None = Query(default=None),
    status: str | None = Query(default=None),
    include_team_defenses: bool = Query(
        default=False,
        description=(
            "Include synthetic fantasy DST rows such as Kansas City "
            "Chiefs Defense in search results."
        ),
    ),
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
    selected_season = normalize_route_season(
        season,
        fallback=2025,
    )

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

    if selected_season is not None:
        filters.append(
            or_(
                Player.rookie_season.is_(None),
                Player.rookie_season <= selected_season,
            )
        )

        filters.append(
            or_(
                Player.last_season.is_(None),
                Player.last_season >= selected_season,
            )
        )

    bye_weeks = build_team_bye_weeks(
        database=database,
        season=selected_season,
    )

    team_defenses = (
        build_team_defense_search_results(
            database=database,
            search=search,
            team=team,
            position=position,
            status=status,
            bye_weeks=bye_weeks,
        )
        if include_team_defenses
        else []
    )

    count_statement = select(func.count()).select_from(Player)

    if filters:
        count_statement = count_statement.where(*filters)

    player_count = database.scalar(count_statement) or 0
    total_players = player_count + len(team_defenses)
    total_pages = ceil(total_players / page_size) if total_players else 0
    offset = (page - 1) * page_size

    players_statement = (
        select(Player)
        .where(*filters)
        .order_by(
            Player.position,
            Player.display_name,
        )
    )

    if include_team_defenses:
        player_results = list(
            database.scalars(players_statement).all()
        )
        attach_player_bye_weeks(player_results, bye_weeks)
        combined_players = [
            *team_defenses,
            *player_results,
        ][offset : offset + page_size]
    else:
        player_results = list(
            database.scalars(
                players_statement.offset(offset).limit(page_size)
            ).all()
        )
        attach_player_bye_weeks(player_results, bye_weeks)
        combined_players = player_results

    attach_player_injuries(combined_players)
    return PaginatedPlayersResponse(
        page=page,
        page_size=page_size,
        total_players=total_players,
        total_pages=total_pages,
        players=combined_players,
    )


def build_team_defense_search_results(
    *,
    database: Session,
    search: str | None,
    team: str | None,
    position: str | None,
    status: str | None,
    bye_weeks: dict[str, int],
) -> list[PlayerResponse]:
    """Build fantasy team-defense rows shaped like player search results."""
    normalized_position = (
        position.strip().upper()
        if position
        else None
    )

    if normalized_position not in {
        None,
        "DST",
        "DEF",
    }:
        return []

    if status and status.strip().lower() not in {
        "act",
        "active",
    }:
        return []

    normalized_team = (
        team.strip().upper()
        if team
        else None
    )
    normalized_search = normalize_search_text(
        search or ""
    )

    statement = select(Team).order_by(Team.team_name)

    if normalized_team:
        statement = statement.where(
            Team.team_abbr == normalized_team,
        )

    teams = list(database.scalars(statement).all())
    results: list[PlayerResponse] = []

    for nfl_team in teams:
        if nfl_team.team_abbr in LEGACY_TEAM_ABBREVIATIONS:
            continue

        if normalized_search and not team_matches_search(
            nfl_team,
            normalized_search,
        ):
            continue

        results.append(
            team_to_defense_response(
                nfl_team,
                bye_week=bye_weeks.get(
                    nfl_team.team_abbr,
                ),
            )
        )

    return results


def team_matches_search(
    nfl_team: Team,
    normalized_search: str,
) -> bool:
    """Return whether a team-defense row matches the search text."""
    terms = [
        nfl_team.team_abbr,
        nfl_team.team_name,
        nfl_team.team_nick or "",
        *TEAM_SEARCH_ALIASES.get(
            nfl_team.team_abbr,
            (),
        ),
        f"{nfl_team.team_name} defense",
        f"{nfl_team.team_nick or ''} defense",
        f"{nfl_team.team_abbr} defense",
        f"{nfl_team.team_name} dst",
        f"{nfl_team.team_nick or ''} dst",
        f"{nfl_team.team_abbr} dst",
    ]

    return any(
        normalized_search
        in normalize_search_text(term)
        for term in terms
    )


def team_to_defense_response(
    nfl_team: Team,
    bye_week: int | None = None,
) -> PlayerResponse:
    """Convert an NFL team to a synthetic fantasy defense result."""
    return PlayerResponse(
        gsis_id=f"TEAM-DEF-{nfl_team.team_abbr}",
        display_name=f"{nfl_team.team_name} Defense",
        common_first_name=nfl_team.team_name,
        first_name=nfl_team.team_name,
        last_name="Defense",
        short_name=f"{nfl_team.team_abbr} DST",
        football_name=nfl_team.team_nick,
        suffix=None,
        birth_date=None,
        position_group="DEF",
        position="DST",
        height=None,
        weight=None,
        headshot=(
            nfl_team.team_logo_espn
            or nfl_team.team_logo_squared
        ),
        college_name=None,
        college_conference=None,
        jersey_number=None,
        rookie_season=None,
        last_season=None,
        latest_team=nfl_team.team_abbr,
        bye_week=bye_week,
        status="ACT",
        years_of_experience=None,
        draft_year=None,
        draft_round=None,
        draft_pick=None,
        draft_team=None,
    )


def attach_player_bye_weeks(
    players: list[Player],
    bye_weeks: dict[str, int],
) -> None:
    """Attach transient bye-week values for response serialization."""
    for player in players:
        player.bye_week = bye_weeks.get(
            player.latest_team or "",
        )


def normalize_search_text(value: str) -> str:
    """Normalize search text for case-insensitive matching."""
    return value.strip().lower()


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
    season: int = Query(default=2025, ge=1999, le=2100),
) -> Player | PlayerResponse:
    """Return one NFL player or synthetic fantasy team defense."""
    selected_season = normalize_route_season(
        season,
        fallback=2025,
    )
    team_defense_abbr = parse_team_defense_id(gsis_id)

    if team_defense_abbr:
        nfl_team = database.get(Team, team_defense_abbr)

        if nfl_team is None:
            raise HTTPException(
                status_code=404,
                detail="Team defense not found.",
            )

        bye_weeks = build_team_bye_weeks(
            database=database,
            season=selected_season,
        )
        return team_to_defense_response(
            nfl_team,
            bye_week=bye_weeks.get(
                nfl_team.team_abbr,
            ),
        )

    player = database.get(Player, gsis_id)

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    bye_weeks = build_team_bye_weeks(
        database=database,
        season=selected_season,
    )
    player.bye_week = bye_weeks.get(
        player.latest_team or "",
    )

    attach_player_injuries([player])
    return player


def normalize_route_season(
    value,
    *,
    fallback: int,
) -> int:
    """Handle normal HTTP values and direct test calls with Query defaults."""
    return value if isinstance(value, int) else fallback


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
