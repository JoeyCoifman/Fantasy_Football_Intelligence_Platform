"""FastAPI routes for database-backed fantasy teams."""

from collections import Counter
from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from models.team import Team
from api.routes.analytics_helpers import (
    ScoringFormat,
)
from schemas.fantasy_team import (
    FantasyLeagueCreate,
    FantasyLeagueResponse,
    FantasyLeagueUpdate,
    FantasyRosterPlayerCreate,
    FantasyRosterPlayerResponse,
    FantasyRosterPlayerUpdate,
    FantasyTeamCreate,
    FantasyTeamDetailResponse,
    FantasyTeamResponse,
    FantasyTeamUpdate,
)
from services.analytics_engine import (
    AnalyticsService,
)
from services.bye_weeks import (
    build_team_bye_weeks,
)


router = APIRouter(
    prefix="/fantasy",
    tags=["Fantasy Teams"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]

STARTER_SLOTS = (
    "QB-1",
    "RB-1",
    "RB-2",
    "WR-1",
    "WR-2",
    "TE-1",
    "FLEX-1",
    "DST-1",
    "K-1",
)

BENCH_SLOTS = tuple(
    f"BENCH-{index}"
    for index in range(1, 8)
)

VALID_ROSTER_SLOTS = (
    *STARTER_SLOTS,
    *BENCH_SLOTS,
)

TEAM_DEFENSE_PREFIX = "TEAM-DEF-"


@router.post(
    "/leagues",
    response_model=FantasyLeagueResponse,
)
def create_fantasy_league(
    payload: FantasyLeagueCreate,
    database: DatabaseSession,
) -> FantasyLeague:
    """Create a manually managed fantasy league."""
    league = FantasyLeague(
        **payload.model_dump()
    )

    normalize_league_settings(league)
    database.add(league)
    commit_or_400(
        database,
        "A fantasy league with those provider details already exists.",
    )
    database.refresh(league)

    return league


@router.get(
    "/leagues",
    response_model=list[FantasyLeagueResponse],
)
def list_fantasy_leagues(
    database: DatabaseSession,
) -> list[FantasyLeague]:
    """Return all fantasy leagues, newest first."""
    statement = select(FantasyLeague).order_by(
        FantasyLeague.id.desc(),
    )

    return list(database.scalars(statement).all())


@router.get(
    "/leagues/{league_id}",
    response_model=FantasyLeagueResponse,
)
def get_fantasy_league(
    league_id: int,
    database: DatabaseSession,
) -> FantasyLeague:
    """Return one fantasy league."""
    return require_league(database, league_id)


@router.get(
    "/leagues/{league_id}/analytics",
)
def get_fantasy_league_analytics(
    league_id: int,
    database: DatabaseSession,
    season: int | None = Query(
        default=None,
        ge=1999,
        le=2100,
    ),
    season_type: str | None = Query(default="REG"),
    scoring_format: ScoringFormat | None = Query(default=None),
) -> dict[str, Any]:
    """Return read-only league analytics from the Analytics Engine."""
    require_league(database, league_id)

    try:
        # AnalyticsService owns league power rankings and team analytics.
        return AnalyticsService(
            database,
        ).get_league_metrics(
            league_id=league_id,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.patch(
    "/leagues/{league_id}",
    response_model=FantasyLeagueResponse,
)
def update_fantasy_league(
    league_id: int,
    payload: FantasyLeagueUpdate,
    database: DatabaseSession,
) -> FantasyLeague:
    """Update allowed fantasy league fields."""
    league = require_league(database, league_id)
    reject_native_direct_mutation(league)

    for field_name, value in payload.model_dump(
        exclude_unset=True,
    ).items():
        setattr(league, field_name, value)

    normalize_league_settings(league)
    commit_or_400(
        database,
        "A fantasy league with those provider details already exists.",
    )
    database.refresh(league)

    return league


@router.delete(
    "/leagues/{league_id}",
    status_code=204,
)
def delete_fantasy_league(
    league_id: int,
    database: DatabaseSession,
) -> Response:
    """Delete one league and its teams and roster players."""
    league = require_league(database, league_id)
    reject_native_direct_mutation(league)
    team_ids = list(
        database.scalars(
            select(FantasyTeam.id).where(
                FantasyTeam.league_id == league.id,
            )
        ).all()
    )

    if team_ids:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id.in_(
                    team_ids,
                )
            )
        )

    database.execute(
        delete(FantasyTeam).where(
            FantasyTeam.league_id == league.id,
        )
    )
    database.delete(league)
    database.commit()

    return Response(status_code=204)


@router.post(
    "/teams",
    response_model=FantasyTeamResponse,
)
def create_fantasy_team(
    payload: FantasyTeamCreate,
    database: DatabaseSession,
) -> FantasyTeam:
    """Create a fantasy team."""
    league = require_league(database, payload.league_id)
    reject_native_direct_mutation(league)

    team = FantasyTeam(
        league_id=payload.league_id,
        name=payload.name,
        draft_position=payload.draft_position,
        owner_name=payload.owner_name,
        favorite_nfl_team=normalize_optional_team(
            payload.favorite_nfl_team
        ),
        external_team_id=payload.external_team_id,
        is_user_team=payload.is_user_team,
    )

    database.add(team)
    commit_or_400(
        database,
        "A fantasy team with those league details already exists.",
    )
    database.refresh(team)

    return team


@router.get(
    "/teams",
    response_model=list[FantasyTeamResponse],
)
def list_fantasy_teams(
    database: DatabaseSession,
    league_id: int | None = Query(default=None),
    is_user_team: bool | None = Query(default=None),
) -> list[FantasyTeam]:
    """Return fantasy teams with optional filters."""
    statement = select(FantasyTeam).order_by(
        FantasyTeam.id.desc(),
    )

    if league_id is not None:
        require_league(database, league_id)
        statement = statement.where(
            FantasyTeam.league_id == league_id,
        )

    if is_user_team is not None:
        statement = statement.where(
            FantasyTeam.is_user_team
            == is_user_team,
        )

    return list(database.scalars(statement).all())


@router.get(
    "/teams/{team_id}",
    response_model=FantasyTeamDetailResponse,
)
def get_fantasy_team(
    team_id: int,
    database: DatabaseSession,
) -> FantasyTeamDetailResponse:
    """Return one fantasy team with league, roster, and summary counts."""
    team = require_team(database, team_id)
    league = require_league(database, team.league_id)
    roster = list_team_roster(
        team_id=team.id,
        database=database,
    )

    return build_team_detail_response(
        team=team,
        league=league,
        roster=roster,
    )


@router.get(
    "/teams/{team_id}/analytics",
)
def get_fantasy_team_analytics(
    team_id: int,
    database: DatabaseSession,
    season: int | None = Query(
        default=None,
        ge=1999,
        le=2100,
    ),
    season_type: str | None = Query(default="REG"),
    scoring_format: ScoringFormat | None = Query(default=None),
) -> dict[str, Any]:
    """Return read-only team analytics from the Analytics Engine."""
    team = require_team(database, team_id)
    league = require_league(database, team.league_id)

    selected_season = (
        season
        if season is not None
        else league.season
    )
    selected_scoring_format = (
        scoring_format
        if scoring_format is not None
        else league.scoring_format
    )

    try:
        # AnalyticsService owns starter/bench points, roster balance,
        # position strengths, position needs, and player analytics.
        return AnalyticsService(
            database,
        ).get_team_metrics(
            team_id=team_id,
            season=selected_season,
            season_type=season_type,
            scoring_format=selected_scoring_format,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.patch(
    "/teams/{team_id}",
    response_model=FantasyTeamResponse,
)
def update_fantasy_team(
    team_id: int,
    payload: FantasyTeamUpdate,
    database: DatabaseSession,
) -> FantasyTeam:
    """Update allowed fantasy team fields."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)

    update_values = payload.model_dump(
        exclude_unset=True,
    )

    if "league_id" in update_values:
        require_league(
            database,
            update_values["league_id"],
        )

    for field_name, value in update_values.items():
        if field_name == "favorite_nfl_team":
            value = normalize_optional_team(value)
        setattr(team, field_name, value)

    commit_or_400(
        database,
        "A fantasy team with those league details already exists.",
    )
    database.refresh(team)

    return team


@router.delete(
    "/teams/{team_id}",
    status_code=204,
)
def delete_fantasy_team(
    team_id: int,
    database: DatabaseSession,
) -> Response:
    """Delete one fantasy team and its roster players."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)

    database.execute(
        delete(FantasyRosterPlayer).where(
            FantasyRosterPlayer.fantasy_team_id
            == team.id,
        )
    )
    database.delete(team)
    database.commit()

    return Response(status_code=204)


@router.post(
    "/teams/{team_id}/roster",
    response_model=FantasyRosterPlayerResponse,
)
def add_fantasy_roster_player(
    team_id: int,
    payload: FantasyRosterPlayerCreate,
    database: DatabaseSession,
) -> FantasyRosterPlayerResponse:
    """Add one player to a fantasy team's roster."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)
    player = validate_roster_payload(
        database=database,
        fantasy_team_id=team.id,
        player_id=payload.player_id,
        roster_slot=payload.roster_slot,
        is_starter=payload.is_starter,
    )

    roster_player = FantasyRosterPlayer(
        league_id=team.league_id,
        fantasy_team_id=team.id,
        player_id=player.gsis_id,
        roster_slot=payload.roster_slot.strip().upper(),
        is_starter=is_starter_slot(payload.roster_slot.strip().upper()),
    )

    database.add(roster_player)
    commit_or_400(
        database,
        "That player or roster slot is already used on this team.",
    )
    database.refresh(roster_player)

    return build_roster_player_response(
        roster_player,
        player,
    )


@router.get(
    "/teams/{team_id}/roster",
    response_model=list[FantasyRosterPlayerResponse],
)
def get_fantasy_team_roster(
    team_id: int,
    database: DatabaseSession,
) -> list[FantasyRosterPlayerResponse]:
    """Return the complete team roster."""
    require_team(database, team_id)
    return list_team_roster(
        team_id=team_id,
        database=database,
    )


@router.patch(
    "/teams/{team_id}/roster/{roster_player_id}",
    response_model=FantasyRosterPlayerResponse,
)
def update_fantasy_roster_player(
    team_id: int,
    roster_player_id: int,
    payload: FantasyRosterPlayerUpdate,
    database: DatabaseSession,
) -> FantasyRosterPlayerResponse:
    """Update one roster player's slot and starter flag."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)
    roster_player = require_roster_player(
        database=database,
        team_id=team_id,
        roster_player_id=roster_player_id,
    )

    next_roster_slot = (
        payload.roster_slot
        if payload.roster_slot is not None
        else roster_player.roster_slot
    )
    next_is_starter = (
        payload.is_starter
        if payload.is_starter is not None
        else roster_player.is_starter
    )

    player = validate_roster_payload(
        database=database,
        fantasy_team_id=team_id,
        player_id=roster_player.player_id,
        roster_slot=next_roster_slot,
        is_starter=next_is_starter,
        current_roster_player_id=roster_player.id,
    )

    roster_player.roster_slot = next_roster_slot
    roster_player.is_starter = next_is_starter

    commit_or_400(
        database,
        "That roster slot is already used on this team.",
    )
    database.refresh(roster_player)

    return build_roster_player_response(
        roster_player,
        player,
    )


@router.delete(
    "/teams/{team_id}/roster/{roster_player_id}",
    status_code=204,
)
def delete_fantasy_roster_player(
    team_id: int,
    roster_player_id: int,
    database: DatabaseSession,
) -> Response:
    """Remove one roster player."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)
    roster_player = require_roster_player(
        database=database,
        team_id=team_id,
        roster_player_id=roster_player_id,
    )

    database.delete(roster_player)
    database.commit()

    return Response(status_code=204)


@router.put(
    "/teams/{team_id}/roster",
    response_model=list[FantasyRosterPlayerResponse],
)
def replace_fantasy_team_roster(
    team_id: int,
    payload: list[FantasyRosterPlayerCreate],
    database: DatabaseSession,
) -> list[FantasyRosterPlayerResponse]:
    """Atomically replace a team's complete roster."""
    team = require_team(database, team_id)
    reject_native_team_mutation(database, team)
    validated_players = validate_full_roster_payload(
        database=database,
        fantasy_team_id=team.id,
        payload=payload,
    )

    try:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id
                == team.id,
            )
        )

        new_roster_players: list[FantasyRosterPlayer] = []

        for item in payload:
            normalized_roster_slot = item.roster_slot.strip().upper()
            roster_player = FantasyRosterPlayer(
                league_id=team.league_id,
                fantasy_team_id=team.id,
                player_id=normalize_player_id(item.player_id),
                roster_slot=normalized_roster_slot,
                is_starter=is_starter_slot(normalized_roster_slot),
            )
            database.add(roster_player)
            new_roster_players.append(roster_player)

        database.commit()

        for roster_player in new_roster_players:
            database.refresh(roster_player)

        players_by_id = {
            player.gsis_id: player
            for player in validated_players
        }

        return [
            build_roster_player_response(
                roster_player,
                players_by_id[
                    roster_player.player_id
                ],
            )
            for roster_player in sorted_roster(
                new_roster_players
            )
        ]
    except IntegrityError as error:
        database.rollback()
        raise HTTPException(
            status_code=400,
            detail=(
                "The roster could not be replaced because it contains "
                "duplicate players or roster slots."
            ),
        ) from error


def require_league(
    database: Session,
    league_id: int,
) -> FantasyLeague:
    """Return a league or raise 404."""
    league = database.get(
        FantasyLeague,
        league_id,
    )

    if league is None:
        raise HTTPException(
            status_code=404,
            detail="Fantasy league not found.",
        )

    return league


def reject_native_direct_mutation(league: FantasyLeague) -> None:
    """Keep unauthenticated legacy CRUD read-only for native leagues."""
    if league.provider == "fantasy_iq":
        raise HTTPException(
            status_code=403,
            detail=(
                "Native league changes require the authenticated league API."
            ),
        )


def reject_native_team_mutation(
    database: Session,
    team: FantasyTeam,
) -> None:
    reject_native_direct_mutation(
        require_league(database, team.league_id)
    )


def normalize_league_settings(
    league: FantasyLeague,
) -> None:
    """Normalize dependent league settings shared by legacy and new UI flows."""
    if league.use_faab and league.faab_budget is None:
        league.faab_budget = 100

    if not league.use_faab:
        league.faab_budget = None

    if (
        league.playoff_team_count is not None
        and league.team_count is not None
        and league.playoff_team_count > league.team_count
    ):
        raise HTTPException(
            status_code=400,
            detail="playoff_team_count cannot exceed team_count.",
        )

    league.draft_rounds = max(
        int(league.draft_rounds),
        minimum_draft_rounds(league),
    )


def minimum_draft_rounds(
    league: FantasyLeague,
) -> int:
    """Return the minimum rounds needed to fill starters and bench."""
    starter_slots = (
        int(league.qb_slots)
        + int(league.rb_slots)
        + int(league.wr_slots)
        + int(league.te_slots)
        + int(league.flex_slots)
        + int(league.superflex_slots)
        + int(league.dst_slots)
        + 1
    )

    return min(
        starter_slots
        + int(league.bench_slots),
        40,
    )


def require_team(
    database: Session,
    team_id: int,
) -> FantasyTeam:
    """Return a fantasy team or raise 404."""
    team = database.get(
        FantasyTeam,
        team_id,
    )

    if team is None:
        raise HTTPException(
            status_code=404,
            detail="Fantasy team not found.",
        )

    return team


def require_player(
    database: Session,
    player_id: str,
) -> Player:
    """Return an NFL player or raise 404."""
    normalized_player_id = normalize_player_id(player_id)
    player = database.get(
        Player,
        normalized_player_id,
    )

    if player is None and is_team_defense_id(normalized_player_id):
        return ensure_team_defense_player(
            database,
            normalized_player_id,
        )

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="NFL player not found.",
        )

    return player


def normalize_player_id(player_id: str) -> str:
    """Normalize roster player IDs while preserving real player IDs."""
    stripped_player_id = player_id.strip()

    if stripped_player_id.upper().startswith(TEAM_DEFENSE_PREFIX):
        return stripped_player_id.upper()

    return stripped_player_id


def normalize_optional_team(
    team: str | None,
) -> str | None:
    """Normalize an optional NFL team abbreviation."""

    if team is None:
        return None

    normalized = team.strip().upper()

    return normalized or None


def is_team_defense_id(player_id: str) -> bool:
    """Return whether a roster player ID represents a team defense."""
    return (
        player_id.startswith(TEAM_DEFENSE_PREFIX)
        and len(player_id) > len(TEAM_DEFENSE_PREFIX)
    )


def ensure_team_defense_player(
    database: Session,
    player_id: str,
) -> Player:
    """Create a virtual Player row for a draftable team defense if needed."""
    team_abbr = player_id.removeprefix(TEAM_DEFENSE_PREFIX)
    team = database.get(Team, team_abbr)

    if team is None:
        raise HTTPException(
            status_code=404,
            detail="NFL team defense not found.",
        )

    defense_player = Player(
        gsis_id=player_id,
        display_name=f"{team.team_name} Defense",
        short_name=f"{team.team_abbr} Defense",
        position_group="DEF",
        position="DST",
        latest_team=team.team_abbr,
        headshot=team.team_logo_squared or team.team_logo_espn,
        status="ACT",
    )
    database.add(defense_player)
    database.flush()

    return defense_player


def require_roster_player(
    *,
    database: Session,
    team_id: int,
    roster_player_id: int,
) -> FantasyRosterPlayer:
    """Return one fantasy roster row or raise 404."""
    roster_player = database.get(
        FantasyRosterPlayer,
        roster_player_id,
    )

    if (
        roster_player is None
        or roster_player.fantasy_team_id
        != team_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Roster entry not found.",
        )

    return roster_player


def validate_roster_payload(
    *,
    database: Session,
    fantasy_team_id: int,
    player_id: str,
    roster_slot: str,
    is_starter: bool,
    current_roster_player_id: int | None = None,
) -> Player:
    """Validate one roster entry and return the NFL player."""
    normalized_player_id = normalize_player_id(player_id)
    normalized_roster_slot = roster_slot.strip().upper()

    if normalized_roster_slot not in VALID_ROSTER_SLOTS:
        raise HTTPException(
            status_code=400,
            detail="Invalid roster slot.",
        )

    if is_starter != is_starter_slot(
        normalized_roster_slot
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "is_starter must be false for bench slots and true "
                "for starter slots."
            ),
        )

    player = require_player(
        database,
        normalized_player_id,
    )

    if not player_is_eligible_for_slot(
        player,
        normalized_roster_slot,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"{player.display_name} is not eligible for "
                f"{slot_label(normalized_roster_slot)}."
            ),
        )

    duplicate_player = find_roster_player_by_field(
        database=database,
        fantasy_team_id=fantasy_team_id,
        field_name="player_id",
        field_value=normalized_player_id,
        current_roster_player_id=current_roster_player_id,
    )

    if duplicate_player is not None:
        raise HTTPException(
            status_code=400,
            detail=(
                "The same player cannot be added twice to one team."
            ),
        )

    duplicate_slot = find_roster_player_by_field(
        database=database,
        fantasy_team_id=fantasy_team_id,
        field_name="roster_slot",
        field_value=normalized_roster_slot,
        current_roster_player_id=current_roster_player_id,
    )

    if duplicate_slot is not None:
        raise HTTPException(
            status_code=400,
            detail="That roster slot is already occupied.",
        )

    return player


def validate_full_roster_payload(
    *,
    database: Session,
    fantasy_team_id: int,
    payload: Sequence[FantasyRosterPlayerCreate],
) -> list[Player]:
    """Validate a complete incoming roster before any DB mutation."""
    player_ids: set[str] = set()
    roster_slots: set[str] = set()
    players: list[Player] = []

    for item in payload:
        normalized_player_id = normalize_player_id(item.player_id)
        normalized_roster_slot = item.roster_slot.strip().upper()

        if normalized_player_id in player_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Duplicate players appear in the replacement roster."
                ),
            )

        if normalized_roster_slot in roster_slots:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Duplicate roster slots appear in the replacement roster."
                ),
            )

        player_ids.add(normalized_player_id)
        roster_slots.add(normalized_roster_slot)

        player = validate_roster_payload_without_current_team_duplicates(
            database=database,
            player_id=normalized_player_id,
            roster_slot=normalized_roster_slot,
            is_starter=item.is_starter,
        )
        players.append(player)

    return players


def validate_roster_payload_without_current_team_duplicates(
    *,
    database: Session,
    player_id: str,
    roster_slot: str,
    is_starter: bool,
) -> Player:
    """Validate one replacement roster item without reading current roster."""
    if roster_slot not in VALID_ROSTER_SLOTS:
        raise HTTPException(
            status_code=400,
            detail="Invalid roster slot.",
        )

    if is_starter != is_starter_slot(roster_slot):
        raise HTTPException(
            status_code=400,
            detail=(
                "is_starter must be false for bench slots and true "
                "for starter slots."
            ),
        )

    player = require_player(database, player_id)

    if not player_is_eligible_for_slot(
        player,
        roster_slot,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"{player.display_name} is not eligible for "
                f"{slot_label(roster_slot)}."
            ),
        )

    return player


def find_roster_player_by_field(
    *,
    database: Session,
    fantasy_team_id: int,
    field_name: str,
    field_value: str,
    current_roster_player_id: int | None,
) -> FantasyRosterPlayer | None:
    """Find one roster row by a constrained field."""
    column = getattr(
        FantasyRosterPlayer,
        field_name,
    )

    statement = select(FantasyRosterPlayer).where(
        FantasyRosterPlayer.fantasy_team_id
        == fantasy_team_id,
        column == field_value,
    )

    if current_roster_player_id is not None:
        statement = statement.where(
            FantasyRosterPlayer.id
            != current_roster_player_id,
        )

    return database.scalar(statement)


def player_is_eligible_for_slot(
    player: Player,
    roster_slot: str,
) -> bool:
    """Return whether an NFL player can occupy the roster slot."""
    position = normalize_position(
        player.position,
    )
    label = slot_label(roster_slot)

    if label == "BENCH":
        return True

    if label == "FLEX":
        return position in {
            "RB",
            "WR",
            "TE",
        }

    if label == "DST":
        return position in {
            "DST",
            "DEF",
        }

    return position == label


def normalize_position(
    position: str | None,
) -> str:
    """Normalize a player position for roster validation and counts."""
    if not position:
        return "OTHER"

    normalized_position = position.upper()

    if normalized_position in {
        "DST",
        "DEF",
    }:
        return "DST"

    if normalized_position in {
        "QB",
        "RB",
        "WR",
        "TE",
        "K",
    }:
        return normalized_position

    return "OTHER"


def is_starter_slot(roster_slot: str) -> bool:
    """Return whether a roster slot is a starter slot."""
    return roster_slot in STARTER_SLOTS


def slot_label(roster_slot: str) -> str:
    """Return a clean slot label."""
    return roster_slot.split("-")[0]


def list_team_roster(
    *,
    team_id: int,
    database: Session,
) -> list[FantasyRosterPlayerResponse]:
    """Return one team's roster with joined player display fields."""
    statement = (
        select(
            FantasyRosterPlayer,
            Player,
        )
        .join(
            Player,
            Player.gsis_id
            == FantasyRosterPlayer.player_id,
        )
        .where(
            FantasyRosterPlayer.fantasy_team_id
            == team_id,
        )
        .order_by(
            FantasyRosterPlayer.is_starter.desc(),
            FantasyRosterPlayer.roster_slot.asc(),
        )
    )

    rows = list(
        database.execute(
            statement,
        ).all()
    )
    team = require_team(database, team_id)
    league = require_league(database, team.league_id)
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=league.season,
    )

    return [
        build_roster_player_response(
            roster_player,
            player,
            bye_week=bye_weeks.get(
                player.latest_team or "",
            ),
        )
        for roster_player, player in rows
    ]


def sorted_roster(
    roster_players: Sequence[FantasyRosterPlayer],
) -> list[FantasyRosterPlayer]:
    """Sort roster rows with starters first and then roster slot."""
    return sorted(
        roster_players,
        key=lambda roster_player: (
            not roster_player.is_starter,
            roster_player.roster_slot,
        ),
    )


def build_roster_player_response(
    roster_player: FantasyRosterPlayer,
    player: Player,
    bye_week: int | None = None,
) -> FantasyRosterPlayerResponse:
    """Build a roster response with player display fields."""
    return FantasyRosterPlayerResponse(
        id=roster_player.id,
        fantasy_team_id=roster_player.fantasy_team_id,
        player_id=roster_player.player_id,
        roster_slot=roster_player.roster_slot,
        is_starter=roster_player.is_starter,
        acquired_at=roster_player.acquired_at,
        created_at=roster_player.created_at,
        updated_at=roster_player.updated_at,
        display_name=player.display_name,
        position=player.position,
        latest_team=player.latest_team,
        headshot=player.headshot,
        bye_week=bye_week,
    )


def build_team_detail_response(
    *,
    team: FantasyTeam,
    league: FantasyLeague,
    roster: list[FantasyRosterPlayerResponse],
) -> FantasyTeamDetailResponse:
    """Build a team detail response with summary counts."""
    starter_count = sum(
        1 for player in roster if player.is_starter
    )
    bench_count = len(roster) - starter_count
    position_counts = Counter(
        normalize_position(player.position)
        for player in roster
    )

    counts = {
        position: position_counts.get(
            position,
            0,
        )
        for position in (
            "QB",
            "RB",
            "WR",
            "TE",
            "DST",
            "K",
            "OTHER",
        )
    }

    return FantasyTeamDetailResponse(
        team=FantasyTeamResponse.model_validate(team),
        league=FantasyLeagueResponse.model_validate(league),
        roster=roster,
        total_players=len(roster),
        starter_count=starter_count,
        bench_count=bench_count,
        open_starter_slots=max(
            0,
            len(STARTER_SLOTS) - starter_count,
        ),
        position_counts=counts,
    )


def commit_or_400(
    database: Session,
    detail: str,
) -> None:
    """Commit and convert integrity failures to HTTP 400."""
    try:
        database.commit()
    except IntegrityError as error:
        database.rollback()
        raise HTTPException(
            status_code=400,
            detail=detail,
        ) from error
