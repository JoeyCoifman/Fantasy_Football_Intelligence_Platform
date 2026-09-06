"""Authoritative multiplayer league draft room service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.draft_pick import DraftPick
from models.draft_session import DraftSession
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from models.player_projection_2026 import PlayerProjection2026
from models.user import User
from schemas.draft_assistant import DraftRecommendationResponse
from schemas.league_draft_room import (
    LeagueDraftCurrentPickResponse,
    LeagueDraftDeleteResponse,
    LeagueDraftPickResponse,
    LeagueDraftRoomStateResponse,
    LeagueDraftRosterSlotResponse,
    LeagueDraftTeamResponse,
    LeagueDraftTimerResponse,
)
from services.analytics_engine import (
    build_bench_slots,
    build_starter_slots,
    get_league_analytics_config,
)
from services.draft_assistant import (
    SINGLE_ROSTER_SPECIALIST_POSITIONS,
    build_draft_board_response,
    build_draft_recommendation_response,
    load_roster_context,
    normalize_position,
)
from services.draft_session import (
    advance_unassigned_native_draft_spots,
    drafting_team_position,
    preferred_starter_slots,
    skip_unfillable_native_draft_pick,
    total_draft_picks,
)
from services.league_membership_service import (
    MembershipNotFoundError,
    require_commissioner,
    require_membership,
)
from services.league_season import record_activity, reset_league_season_data


LIVE_DRAFT_STATUS = "live"
PAUSED_DRAFT_STATUS = "paused"
COMPLETE_DRAFT_STATUS = "complete"


class LeagueDraftRoomError(ValueError):
    """Base error for league draft room operations."""


def get_league_draft_room_state(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """Return the persisted multiplayer draft room state for one user."""
    league, session, membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        lock_session=True,
    )
    advance_unassigned_native_draft_spots(
        database=database,
        league=league,
        session=session,
    )
    process_expired_autodraft(
        database=database,
        league=league,
        session=session,
    )
    my_team = get_user_league_team(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=membership.role == "commissioner",
        my_team=my_team,
    )


def record_league_draft_pick(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    player_id: str,
) -> LeagueDraftRoomStateResponse:
    """Record a normal member pick for the team currently on the clock."""
    league, session, membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        lock_session=True,
    )
    my_team = get_user_league_team(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )
    if my_team is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have a team in this league.",
        )

    advance_unassigned_native_draft_spots(
        database=database,
        league=league,
        session=session,
    )

    if process_expired_autodraft(
        database=database,
        league=league,
        session=session,
    ):
        return build_league_draft_room_state(
            database=database,
            league=league,
            session=session,
            user_id=user_id,
            is_commissioner=membership.role == "commissioner",
            my_team=my_team,
        )

    current_team = get_current_draft_team(
        database=database,
        session=session,
    )
    if (
        current_team is None
        or current_team.id != my_team.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="It is not your draft pick.",
        )

    make_pick_transaction(
        database=database,
        league=league,
        session=session,
        fantasy_team=current_team,
        player_id=player_id,
        selected_by_user_id=user_id,
        is_commissioner_override=False,
        is_autodraft=False,
    )

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=membership.role == "commissioner",
        my_team=my_team,
    )


def record_commissioner_override_pick(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    player_id: str,
    fantasy_team_id: int | None = None,
) -> LeagueDraftRoomStateResponse:
    """Record a commissioner-administered pick for the team on the clock."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        lock_session=True,
    )
    advance_unassigned_native_draft_spots(
        database=database,
        league=league,
        session=session,
    )
    current_team = get_current_draft_team(
        database=database,
        session=session,
    )
    if current_team is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No team is currently on the clock.",
        )

    if (
        fantasy_team_id is not None
        and fantasy_team_id != current_team.id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Commissioner picks must match the team currently on the clock.",
        )

    make_pick_transaction(
        database=database,
        league=league,
        session=session,
        fantasy_team=current_team,
        player_id=player_id,
        selected_by_user_id=user_id,
        is_commissioner_override=True,
        is_autodraft=False,
    )

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def pause_league_draft(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """Pause a live league draft as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        lock_session=True,
    )
    timer = calculate_timer(
        league=league,
        session=session,
    )
    league.draft_status = PAUSED_DRAFT_STATUS
    session.paused_remaining_seconds = timer.remaining_seconds
    database.commit()
    database.refresh(session)
    database.refresh(league)

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def resume_league_draft(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """Resume a paused league draft as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        allow_paused=True,
        lock_session=True,
    )
    remaining_seconds = (
        session.paused_remaining_seconds
        if session.paused_remaining_seconds is not None
        else league.draft_pick_seconds
    )
    elapsed_seconds = max(
        league.draft_pick_seconds - remaining_seconds,
        0,
    )
    league.draft_status = LIVE_DRAFT_STATUS
    session.current_pick_started_at = (
        datetime.now(timezone.utc)
        - timedelta(seconds=elapsed_seconds)
    )
    session.paused_remaining_seconds = None
    database.commit()
    database.refresh(session)
    database.refresh(league)

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def undo_league_draft_pick(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """Undo the latest league draft pick as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        allow_paused=True,
        lock_session=True,
    )
    pick = latest_pick(
        database=database,
        session_id=session.id,
    )
    if pick is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="There are no picks to undo.",
        )

    if pick.fantasy_team_id is not None:
        roster_player = database.scalar(
            select(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id
                == pick.fantasy_team_id,
                FantasyRosterPlayer.player_id == pick.player_id,
            )
        )
        if roster_player is not None:
            database.delete(roster_player)

    session.current_overall_pick = pick.overall_pick
    session.status = "in_progress"
    league.draft_status = LIVE_DRAFT_STATUS
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    database.delete(pick)
    database.commit()
    database.refresh(session)
    database.refresh(league)

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def complete_league_draft(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """End the current shared league draft as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        allow_paused=True,
        lock_session=True,
    )
    complete_session_and_league(
        database=database,
        league=league,
        session=session,
    )
    database.commit()
    database.refresh(session)
    database.refresh(league)

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def reset_league_draft(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftRoomStateResponse:
    """Reset all picks from a league draft as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        allow_paused=True,
        lock_session=True,
    )
    delete_draft_roster_rows(
        database=database,
        session_id=session.id,
    )
    reset_league_season_data(database, league.id)

    database.execute(
        delete(DraftPick).where(
            DraftPick.draft_session_id == session.id,
        )
    )
    session.current_overall_pick = 1
    session.status = "in_progress"
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    league.draft_status = LIVE_DRAFT_STATUS
    database.commit()
    database.refresh(session)
    database.refresh(league)

    return build_league_draft_room_state(
        database=database,
        league=league,
        session=session,
        user_id=user_id,
        is_commissioner=True,
        my_team=get_user_league_team(
            database=database,
            league_id=league_id,
            user_id=user_id,
        ),
    )


def delete_league_draft(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueDraftDeleteResponse:
    """Delete the current shared league draft as commissioner."""
    league, session, _membership = require_league_draft_context(
        database=database,
        league_id=league_id,
        user_id=user_id,
        commissioner_only=True,
        allow_paused=True,
        lock_session=True,
    )
    deleted_session_id = session.id
    deleted_roster_rows = delete_draft_roster_rows(
        database=database,
        session_id=session.id,
    )
    reset_league_season_data(database, league.id)
    deleted_picks_result = database.execute(
        delete(DraftPick).where(
            DraftPick.draft_session_id == session.id,
        )
    )
    deleted_picks = deleted_picks_result.rowcount or 0

    database.delete(session)
    league.status = "active"
    league.draft_status = "unscheduled"
    league.active_draft_session_id = None
    league.draft_scheduled_at = None
    league.draft_order_locked = False
    league.draft_room_note = None
    database.commit()
    database.refresh(league)

    return LeagueDraftDeleteResponse(
        league_id=league.id,
        deleted_draft_session_id=deleted_session_id,
        deleted_picks=deleted_picks,
        deleted_roster_rows=deleted_roster_rows,
        draft_status=league.draft_status,
        league_status=league.status,
    )


def delete_draft_roster_rows(
    *,
    database: Session,
    session_id: int,
) -> int:
    """Delete roster rows created by picks in one draft session."""
    session = database.get(DraftSession, session_id)
    if session is not None and session.league_id is not None:
        team_ids = list(
            database.scalars(
                select(FantasyTeam.id).where(
                    FantasyTeam.league_id == session.league_id,
                )
            ).all()
        )
        if not team_ids:
            return 0

        result = database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id.in_(team_ids)
            )
        )
        return result.rowcount or 0

    deleted_count = 0
    pick_team_player_rows = database.execute(
        select(
            DraftPick.fantasy_team_id,
            DraftPick.player_id,
        ).where(
            DraftPick.draft_session_id == session_id,
            DraftPick.fantasy_team_id.is_not(None),
        )
    ).all()
    for fantasy_team_id, player_id in pick_team_player_rows:
        result = database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id
                == fantasy_team_id,
                FantasyRosterPlayer.player_id == player_id,
            )
        )
        deleted_count += result.rowcount or 0
    return deleted_count


def require_league_draft_context(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    commissioner_only: bool = False,
    allow_paused: bool = False,
    lock_session: bool = False,
) -> tuple[FantasyLeague, DraftSession, object]:
    """Return league/session/membership or raise an HTTP error."""
    league = database.get(FantasyLeague, league_id)
    if league is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fantasy league was not found.",
        )

    try:
        membership = (
            require_commissioner(
                database=database,
                league_id=league_id,
                user_id=user_id,
            )
            if commissioner_only
            else require_membership(
                database=database,
                league_id=league_id,
                user_id=user_id,
            )
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Commissioner access is required."
                if commissioner_only
                else "You do not have access to this league."
            ),
        ) from exc

    statement = select(DraftSession).where(
        DraftSession.league_id == league_id,
        DraftSession.status.in_(["in_progress", "complete"]),
    )
    if lock_session:
        statement = statement.with_for_update()
    session = database.scalar(
        statement.order_by(DraftSession.updated_at.desc())
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No shared draft session exists for this league.",
        )

    if (
        league.draft_status == PAUSED_DRAFT_STATUS
        and not allow_paused
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This draft is paused.",
        )

    return league, session, membership


def make_pick_transaction(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
    fantasy_team: FantasyTeam,
    player_id: str,
    selected_by_user_id: UUID,
    is_commissioner_override: bool,
    is_autodraft: bool,
) -> None:
    """Validate and atomically persist one draft pick."""
    if session.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This draft is not in progress.",
        )
    if league.draft_status != LIVE_DRAFT_STATUS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This draft is not live.",
        )

    current_pick = calculate_current_pick(
        database=database,
        session=session,
        user_id=selected_by_user_id,
        my_team=fantasy_team,
    )
    if current_pick.is_complete:
        complete_session_and_league(
            database=database,
            league=league,
            session=session,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This draft is already complete.",
        )

    if current_pick.current_team_id != fantasy_team.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="That team is not currently on the clock.",
        )

    player = database.get(Player, player_id)
    if player is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player was not found.",
        )

    if player_already_drafted(
        database=database,
        session_id=session.id,
        player_id=player_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That player has already been drafted.",
        )

    roster_slot = find_best_roster_slot(
        database=database,
        league=league,
        fantasy_team=fantasy_team,
        player=player,
    )
    if roster_slot is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That team does not have a valid open roster slot.",
        )

    pick = DraftPick(
        draft_session_id=session.id,
        overall_pick=current_pick.current_overall_pick,
        round=current_pick.current_round,
        pick_in_round=current_pick.current_pick_in_round,
        drafting_team_position=current_pick.current_draft_spot or 0,
        fantasy_team_id=fantasy_team.id,
        selected_by_user_id=selected_by_user_id,
        player_id=player_id,
        is_user_pick=not is_commissioner_override,
        is_autodraft=is_autodraft,
    )
    database.add(pick)
    database.add(
        FantasyRosterPlayer(
            league_id=league.id,
            fantasy_team_id=fantasy_team.id,
            player_id=player_id,
            roster_slot=roster_slot,
            is_starter=is_starter_slot(
                database=database,
                league=league,
                roster_slot=roster_slot,
            ),
        )
    )
    record_activity(
        database,
        league_id=league.id,
        transaction_type="draft_pick",
        actor_user_id=selected_by_user_id,
        team_id=fantasy_team.id,
        player_id=player_id,
        summary=(
            f"{fantasy_team.name} drafted {player.display_name} "
            f"with pick {current_pick.current_overall_pick}."
        ),
        details={
            "draft_session_id": session.id,
            "overall_pick": current_pick.current_overall_pick,
            "round": current_pick.current_round,
            "is_autodraft": is_autodraft,
            "commissioner_override": is_commissioner_override,
        },
    )

    session.current_overall_pick += 1
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None

    advance_unassigned_native_draft_spots(
        database=database,
        league=league,
        session=session,
        commit=False,
    )

    if session.current_overall_pick > total_draft_picks(session):
        complete_session_and_league(
            database=database,
            league=league,
            session=session,
        )

    try:
        database.commit()
    except IntegrityError as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This pick was already recorded. Refresh the draft room.",
        ) from exc

    database.refresh(session)
    database.refresh(league)


def build_league_draft_room_state(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
    user_id: UUID,
    is_commissioner: bool,
    my_team: FantasyTeam | None,
) -> LeagueDraftRoomStateResponse:
    """Build full room state from persisted data."""
    teams = list_draft_teams(
        database=database,
        league_id=league.id,
    )
    picks = list_pick_responses(
        database=database,
        session_id=session.id,
    )
    drafted_player_ids = [
        pick.player_id
        for pick in picks
    ]
    current_pick = calculate_current_pick(
        database=database,
        session=session,
        user_id=user_id,
        my_team=my_team,
    )
    board = build_draft_board_response(
        database=database,
        season=session.season,
        scoring_format=session.scoring_format,
        drafted_player_ids=drafted_player_ids,
        team_id=my_team.id if my_team else None,
        league_id=league.id,
        draft_round=current_pick.current_round,
        round_count=session.round_count,
        limit=100,
    )
    recommendation: DraftRecommendationResponse | None = None
    if (
        my_team is not None
        and current_pick.is_my_pick
        and board.players
        and not current_pick.is_complete
    ):
        roster_context = load_roster_context(
            database=database,
            team_id=my_team.id,
            league_id=league.id,
            season=session.season,
            scoring_format=session.scoring_format,
        )
        recommendation = build_draft_recommendation_response(
            board=board,
            roster_context=roster_context,
            draft_round=current_pick.current_round,
            pick=current_pick.current_overall_pick,
        )

    return LeagueDraftRoomStateResponse(
        league_id=league.id,
        league_name=league.name,
        draft_session_id=session.id,
        draft_status=league.draft_status,
        session_status=session.status,
        draft_type=session.draft_type,
        team_count=session.team_count,
        round_count=session.round_count,
        my_team_id=my_team.id if my_team else None,
        my_draft_position=my_team.draft_position if my_team else None,
        is_commissioner=is_commissioner,
        current_pick=current_pick,
        timer=calculate_timer(
            league=league,
            session=session,
        ),
        teams=teams,
        picks=picks,
        recent_picks=list(reversed(picks[-8:])),
        drafted_player_ids=drafted_player_ids,
        available_players=board.players,
        recommendation=recommendation,
        my_roster=list_roster_slots(
            database=database,
            fantasy_team_id=my_team.id if my_team else None,
        ),
    )


def process_expired_autodraft(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
) -> bool:
    """Auto-pick for the team on the clock when its timer has expired."""
    if (
        league.draft_status != LIVE_DRAFT_STATUS
        or session.status != "in_progress"
        or session.current_pick_started_at is None
    ):
        return False

    started_at = session.current_pick_started_at
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)

    elapsed_seconds = int(
        (
            datetime.now(timezone.utc)
            - started_at
        ).total_seconds()
    )
    if elapsed_seconds < league.draft_pick_seconds:
        return False

    current_team = get_current_draft_team(
        database=database,
        session=session,
    )
    if current_team is None:
        return False

    player_id = select_autodraft_player_id(
        database=database,
        league=league,
        session=session,
        fantasy_team=current_team,
    )
    if player_id is None:
        skip_unfillable_native_draft_pick(
            database=database,
            session=session,
            league=league,
            fantasy_team=current_team,
            reason="No legal player was available for auto-draft.",
        )
        return True

    selected_by_user_id = (
        league.commissioner_user_id
        or current_team.user_id
    )
    if selected_by_user_id is None:
        return False

    make_pick_transaction(
        database=database,
        league=league,
        session=session,
        fantasy_team=current_team,
        player_id=player_id,
        selected_by_user_id=selected_by_user_id,
        is_commissioner_override=True,
        is_autodraft=True,
    )
    return True


def select_autodraft_player_id(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
    fantasy_team: FantasyTeam,
) -> str | None:
    """Return the highest draft-score player who fits the team roster."""
    current_pick = calculate_current_pick(
        database=database,
        session=session,
        user_id=(
            fantasy_team.user_id
            or UUID("00000000-0000-0000-0000-000000000000")
        ),
        my_team=fantasy_team,
    )
    drafted_player_ids = list(
        database.scalars(
            select(DraftPick.player_id).where(
                DraftPick.draft_session_id == session.id,
            )
        ).all()
    )
    board = build_draft_board_response(
        database=database,
        season=session.season,
        scoring_format=session.scoring_format,
        drafted_player_ids=drafted_player_ids,
        team_id=fantasy_team.id,
        league_id=league.id,
        draft_round=current_pick.current_round,
        round_count=session.round_count,
        limit=250,
    )

    for candidate in sorted(
        board.players,
        key=lambda player: player.draft_score,
        reverse=True,
    ):
        player = database.get(
            Player,
            candidate.player_id,
        )
        if player is None:
            continue

        normalized_position = normalize_position(
            player.position,
        )
        if (
            normalized_position
            in SINGLE_ROSTER_SPECIALIST_POSITIONS
            and fantasy_team_has_position(
                database=database,
                fantasy_team_id=fantasy_team.id,
                position=normalized_position,
            )
        ):
            continue

        if (
            find_best_roster_slot(
                database=database,
                league=league,
                fantasy_team=fantasy_team,
                player=player,
            )
            is not None
        ):
            return candidate.player_id

    return select_projected_autodraft_player_id(
        database=database,
        league=league,
        session=session,
        fantasy_team=fantasy_team,
        drafted_player_ids=set(drafted_player_ids),
    )


def select_projected_autodraft_player_id(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
    fantasy_team: FantasyTeam,
    drafted_player_ids: set[str],
) -> str | None:
    """Fallback to uploaded projections when board candidates are unavailable."""
    projection_rows = database.execute(
        select(PlayerProjection2026, Player)
        .join(Player, Player.gsis_id == PlayerProjection2026.player_id)
        .where(
            PlayerProjection2026.season == session.season,
            PlayerProjection2026.scoring_format == session.scoring_format,
            PlayerProjection2026.player_id.not_in(drafted_player_ids),
        )
    ).all()
    sorted_rows = sorted(
        projection_rows,
        key=lambda row: float(row[0].projected_ppg or 0.0),
        reverse=True,
    )

    for _projection, player in sorted_rows:
        if (
            find_best_roster_slot(
                database=database,
                league=league,
                fantasy_team=fantasy_team,
                player=player,
            )
            is not None
        ):
            return player.gsis_id

    return None


def calculate_current_pick(
    *,
    database: Session,
    session: DraftSession,
    user_id: UUID,
    my_team: FantasyTeam | None,
) -> LeagueDraftCurrentPickResponse:
    """Return authoritative current pick state."""
    max_picks = total_draft_picks(session)
    current_overall_pick = min(
        max(session.current_overall_pick, 1),
        max_picks + 1,
    )
    is_complete = (
        session.status == "complete"
        or current_overall_pick > max_picks
    )
    if is_complete:
        return LeagueDraftCurrentPickResponse(
            current_overall_pick=current_overall_pick,
            current_round=session.round_count,
            current_pick_in_round=session.team_count,
            is_my_pick=False,
            is_complete=True,
        )

    current_round = (
        (current_overall_pick - 1)
        // session.team_count
    ) + 1
    pick_in_round = (
        (current_overall_pick - 1)
        % session.team_count
    ) + 1
    draft_spot = drafting_team_position(
        team_count=session.team_count,
        draft_type=session.draft_type,
        round_number=current_round,
        pick_in_round=pick_in_round,
    )
    team_row = get_team_for_draft_spot(
        database=database,
        league_id=session.league_id,
        draft_position=draft_spot,
    )

    return LeagueDraftCurrentPickResponse(
        current_overall_pick=current_overall_pick,
        current_round=current_round,
        current_pick_in_round=pick_in_round,
        current_team_id=team_row.team.id if team_row else None,
        current_team_name=team_row.team.name if team_row else None,
        current_draft_spot=draft_spot,
        current_user_id=team_row.user.id if team_row and team_row.user else None,
        current_manager_name=(
            team_row.user.display_name
            if team_row and team_row.user
            else None
        ),
        is_my_pick=bool(
            my_team is not None
            and team_row is not None
            and team_row.team.id == my_team.id
            and team_row.team.user_id == user_id
        ),
        is_complete=False,
    )


class DraftTeamRow:
    """Internal draft team row."""

    def __init__(
        self,
        *,
        team: FantasyTeam,
        user: User | None,
    ) -> None:
        self.team = team
        self.user = user


def get_team_for_draft_spot(
    *,
    database: Session,
    league_id: int | None,
    draft_position: int,
) -> DraftTeamRow | None:
    """Return team/user for one draft position."""
    if league_id is None:
        return None
    row = database.execute(
        select(FantasyTeam, User)
        .outerjoin(User, User.id == FantasyTeam.user_id)
        .where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.draft_position == draft_position,
        )
    ).first()
    if row is None:
        return None
    team, user = row
    return DraftTeamRow(team=team, user=user)


def get_current_draft_team(
    *,
    database: Session,
    session: DraftSession,
) -> FantasyTeam | None:
    """Return the current team on the clock."""
    current_pick = calculate_current_pick(
        database=database,
        session=session,
        user_id=UUID("00000000-0000-0000-0000-000000000000"),
        my_team=None,
    )
    if current_pick.current_team_id is None:
        return None
    return database.get(
        FantasyTeam,
        current_pick.current_team_id,
    )


def list_draft_teams(
    *,
    database: Session,
    league_id: int,
) -> list[LeagueDraftTeamResponse]:
    """Return teams ordered by draft position."""
    rows = database.execute(
        select(FantasyTeam, User)
        .outerjoin(User, User.id == FantasyTeam.user_id)
        .where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.draft_position.is_not(None),
        )
        .order_by(FantasyTeam.draft_position.asc())
    ).all()
    return [
        LeagueDraftTeamResponse(
            team_id=team.id,
            team_name=team.name,
            draft_position=team.draft_position or 0,
            user_id=team.user_id,
            manager_name=user.display_name if user else team.owner_name,
        )
        for team, user in rows
    ]


def list_pick_responses(
    *,
    database: Session,
    session_id: int,
) -> list[LeagueDraftPickResponse]:
    """Return persisted picks with player and team display fields."""
    rows = database.execute(
        select(DraftPick, Player, FantasyTeam)
        .join(Player, Player.gsis_id == DraftPick.player_id)
        .outerjoin(FantasyTeam, FantasyTeam.id == DraftPick.fantasy_team_id)
        .where(DraftPick.draft_session_id == session_id)
        .order_by(DraftPick.overall_pick.asc())
    ).all()
    return [
        LeagueDraftPickResponse(
            id=pick.id,
            draft_session_id=pick.draft_session_id,
            overall_pick=pick.overall_pick,
            round=pick.round,
            pick_in_round=pick.pick_in_round,
            drafting_team_position=pick.drafting_team_position,
            fantasy_team_id=pick.fantasy_team_id,
            fantasy_team_name=team.name if team else None,
            selected_by_user_id=pick.selected_by_user_id,
            player_id=pick.player_id,
            display_name=player.display_name,
            position=normalize_position(player.position),
            team=player.latest_team,
            headshot=player.headshot,
            is_autodraft=pick.is_autodraft,
            created_at=pick.created_at,
        )
        for pick, player, team in rows
    ]


def list_roster_slots(
    *,
    database: Session,
    fantasy_team_id: int | None,
) -> list[LeagueDraftRosterSlotResponse]:
    """Return rostered drafted players for one team."""
    if fantasy_team_id is None:
        return []
    rows = database.execute(
        select(FantasyRosterPlayer, Player)
        .join(Player, Player.gsis_id == FantasyRosterPlayer.player_id)
        .where(FantasyRosterPlayer.fantasy_team_id == fantasy_team_id)
        .order_by(FantasyRosterPlayer.created_at.asc())
    ).all()
    return [
        LeagueDraftRosterSlotResponse(
            roster_slot=roster_player.roster_slot,
            is_starter=roster_player.is_starter,
            player_id=roster_player.player_id,
            display_name=player.display_name,
            position=normalize_position(player.position),
            team=player.latest_team,
            headshot=player.headshot,
        )
        for roster_player, player in rows
    ]


def calculate_timer(
    *,
    league: FantasyLeague,
    session: DraftSession,
) -> LeagueDraftTimerResponse:
    """Return server-authoritative timer display values."""
    pick_clock_seconds = league.draft_pick_seconds
    if league.draft_status == PAUSED_DRAFT_STATUS:
        return LeagueDraftTimerResponse(
            pick_clock_seconds=pick_clock_seconds,
            started_at=session.current_pick_started_at,
            remaining_seconds=session.paused_remaining_seconds,
            is_paused=True,
        )
    if (
        session.current_pick_started_at is None
        or session.status == "complete"
    ):
        return LeagueDraftTimerResponse(
            pick_clock_seconds=pick_clock_seconds,
            started_at=session.current_pick_started_at,
            remaining_seconds=None,
            is_paused=False,
        )

    started_at = session.current_pick_started_at
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)

    elapsed_seconds = int(
        (
            datetime.now(timezone.utc)
            - started_at
        ).total_seconds()
    )
    return LeagueDraftTimerResponse(
        pick_clock_seconds=pick_clock_seconds,
        started_at=session.current_pick_started_at,
        remaining_seconds=max(
            pick_clock_seconds - elapsed_seconds,
            0,
        ),
        is_paused=False,
    )


def find_best_roster_slot(
    *,
    database: Session,
    league: FantasyLeague,
    fantasy_team: FantasyTeam,
    player: Player,
) -> str | None:
    """Return the best roster slot for a team/player pick."""
    normalized_position = normalize_position(player.position)
    if (
        normalized_position in SINGLE_ROSTER_SPECIALIST_POSITIONS
        and fantasy_team_has_position(
            database=database,
            fantasy_team_id=fantasy_team.id,
            position=normalized_position,
        )
    ):
        return None

    starter_slots = tuple(
        build_starter_slots(
            get_league_analytics_config(
                database=database,
                league_id=league.id,
            )
        )
    )
    bench_slots = tuple(
        build_bench_slots(
            get_league_analytics_config(
                database=database,
                league_id=league.id,
            )
        )
    )
    occupied_slots = set(
        database.scalars(
            select(FantasyRosterPlayer.roster_slot).where(
                FantasyRosterPlayer.fantasy_team_id == fantasy_team.id
            )
        ).all()
    )

    for slot in preferred_starter_slots(
        normalized_position,
        starter_slots,
    ):
        if slot not in occupied_slots:
            return slot

    for slot in bench_slots:
        if slot not in occupied_slots:
            return slot

    return None


def is_starter_slot(
    *,
    database: Session,
    league: FantasyLeague,
    roster_slot: str,
) -> bool:
    """Return whether a roster slot is a league starter slot."""
    config = get_league_analytics_config(
        database=database,
        league_id=league.id,
    )
    return roster_slot in set(build_starter_slots(config))


def fantasy_team_has_position(
    *,
    database: Session,
    fantasy_team_id: int,
    position: str,
) -> bool:
    """Return whether a fantasy team already drafted a position."""
    normalized_position = normalize_position(position)
    player_ids = database.scalars(
        select(FantasyRosterPlayer.player_id).where(
            FantasyRosterPlayer.fantasy_team_id == fantasy_team_id
        )
    ).all()
    if not player_ids:
        return False
    return (
        database.scalar(
            select(func.count())
            .select_from(Player)
            .where(
                Player.gsis_id.in_(player_ids),
                Player.position == normalized_position,
            )
        )
        or 0
    ) > 0


def get_user_league_team(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> FantasyTeam | None:
    """Return one user's fantasy team in a league."""
    return database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == user_id,
        )
    )


def player_already_drafted(
    *,
    database: Session,
    session_id: int,
    player_id: str,
) -> bool:
    """Return whether player is already drafted in the session."""
    return (
        database.scalar(
            select(func.count())
            .select_from(DraftPick)
            .where(
                DraftPick.draft_session_id == session_id,
                DraftPick.player_id == player_id,
            )
        )
        or 0
    ) > 0


def latest_pick(
    *,
    database: Session,
    session_id: int,
) -> DraftPick | None:
    """Return latest pick in a draft session."""
    return database.scalar(
        select(DraftPick)
        .where(DraftPick.draft_session_id == session_id)
        .order_by(DraftPick.overall_pick.desc())
    )


def complete_session_and_league(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession,
) -> None:
    """Mark draft complete in both session and league."""
    session.status = "complete"
    league.draft_status = COMPLETE_DRAFT_STATUS
    league.status = "active"
    league.active_draft_session_id = session.id
    session.current_pick_started_at = None
    session.paused_remaining_seconds = None
