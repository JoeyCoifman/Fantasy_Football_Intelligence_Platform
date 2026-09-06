"""API routes for fantasy league settings."""

from datetime import datetime, timedelta, timezone
from random import SystemRandom
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from api.routes.fantasy_team import (
    build_team_detail_response,
    list_team_roster,
)
from models.draft_session import DraftSession
from models.draft_pick import DraftPick
from models.fantasy_league import FantasyLeague
from models.fantasy_team import FantasyTeam
from models.league_commissioner_request import (
    LeagueCommissionerRequest,
)
from models.league_invitation import LeagueInvitation
from models.league_membership import LeagueMembership
from models.league_season import LeagueNotification
from models.user import User
from schemas.fantasy_league import (
    FantasyLeagueCreate,
    FantasyLeagueResponse,
    FantasyLeagueUpdate,
    LeagueCommissionerRequestCreate,
    LeagueCommissionerRequestResponse,
    LeagueCommissionerRequestUpdate,
    LeagueDraftLaunchResponse,
    LeagueDraftOrderUpdate,
    LeagueDraftStateResponse,
    LeagueInvitationCreate,
    LeagueInvitationResponse,
    LeagueMemberResponse,
    NativeFantasyLeagueResponse,
)
from schemas.fantasy_team import FantasyTeamDetailResponse
from services.league_settings import (
    create_fantasy_league,
    get_fantasy_league,
    list_fantasy_leagues_for_user,
    update_fantasy_league,
)
from services.league_season import notify, record_activity
from services.league_invitation_service import (
    DuplicatePendingInvitationError,
    LeagueInvitationError,
    create_invitation,
)
from services.league_membership_service import (
    DuplicateMembershipError,
    LeagueNotFoundError,
    MembershipNotFoundError,
    require_commissioner,
    require_membership,
)
from services.draft_session import (
    activate_scheduled_native_draft_if_ready,
    calculate_pick_state,
    delete_native_league_roster_rows,
)
from services.supabase_invite_email import (
    InvitationEmailResult,
    send_league_invitation_email,
)


router = APIRouter(
    prefix="/leagues",
    tags=["Native Leagues"],
)


@router.post(
    "",
    response_model=NativeFantasyLeagueResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_league(
    payload: FantasyLeagueCreate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> NativeFantasyLeagueResponse:
    """Create a configurable fantasy league."""

    try:
        league = create_fantasy_league(
            database=database,
            payload=payload,
            commissioner_user_id=current_user.id,
        )
        membership = require_membership(
            database=database,
            league_id=league.id,
            user_id=current_user.id,
        )

        return build_native_league_response(
            league=league,
            membership=membership,
        )

    except Exception:
        database.rollback()
        raise


@router.get(
    "",
    response_model=list[NativeFantasyLeagueResponse],
)
def list_leagues(
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> list[NativeFantasyLeagueResponse]:
    """Return active native leagues for the authenticated user."""

    rows = list_fantasy_leagues_for_user(
        database=database,
        user_id=current_user.id,
    )

    return [
        build_native_league_response(
            league=league,
            membership=membership,
        )
        for league, membership in rows
    ]


@router.get(
    "/{league_id}",
    response_model=NativeFantasyLeagueResponse,
)
def get_league(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> NativeFantasyLeagueResponse:
    """Return one fantasy league."""

    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        membership = require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )

        return build_native_league_response(
            league=league,
            membership=membership,
        )

    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{league_id}",
    response_model=NativeFantasyLeagueResponse,
)
def update_league(
    league_id: int,
    payload: FantasyLeagueUpdate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> NativeFantasyLeagueResponse:
    """Update fantasy league settings."""

    try:
        existing_league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        membership = require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
        changed_fields = sorted(
            field_name
            for field_name, value in payload.model_dump(exclude_unset=True).items()
            if getattr(existing_league, field_name, None) != value
        )
        league = update_fantasy_league(
            database=database,
            league_id=league_id,
            payload=payload,
            commit=False,
        )
        if changed_fields:
            record_activity(
                database,
                league_id=league.id,
                transaction_type="commissioner_settings",
                summary="Commissioner updated league settings.",
                actor_user_id=current_user.id,
                details={"fields": changed_fields},
            )
        database.commit()
        database.refresh(league)

        return build_native_league_response(
            league=league,
            membership=membership,
        )

    except MembershipNotFoundError as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        database.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
                if "not found" in str(exc).lower()
                else status.HTTP_400_BAD_REQUEST
            ),
            detail=str(exc),
        ) from exc


@router.delete(
    "/{league_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_league_member(
    league_id: int,
    member_user_id: UUID,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Remove a member and all data owned by their team in this league."""
    try:
        league = get_fantasy_league(database=database, league_id=league_id)
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    membership = database.scalar(
        select(LeagueMembership).where(
            LeagueMembership.league_id == league_id,
            LeagueMembership.user_id == member_user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="League member was not found.")
    if membership.role == "commissioner" or member_user_id == league.commissioner_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The league commissioner cannot be removed.",
        )
    if league.draft_status in {"scheduled", "live", "paused"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Members cannot be removed while the league draft is active.",
        )

    team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == member_user_id,
        )
    )
    if team is not None:
        database.delete(team)
    database.execute(
        delete(LeagueNotification).where(
            LeagueNotification.league_id == league_id,
            LeagueNotification.user_id == member_user_id,
        )
    )
    database.execute(
        delete(LeagueCommissionerRequest).where(
            LeagueCommissionerRequest.league_id == league_id,
            LeagueCommissionerRequest.user_id == member_user_id,
        )
    )
    database.delete(membership)
    database.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{league_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_native_league(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Permanently delete a native league and all league-owned data."""
    try:
        league = get_fantasy_league(database=database, league_id=league_id)
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    session_ids = list(
        database.scalars(
            select(DraftSession.id).where(DraftSession.league_id == league_id)
        ).all()
    )
    league.active_draft_session_id = None
    database.flush()
    if session_ids:
        database.execute(
            delete(DraftPick).where(DraftPick.draft_session_id.in_(session_ids))
        )
        database.execute(delete(DraftSession).where(DraftSession.id.in_(session_ids)))
    database.delete(league)
    database.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{league_id}/draft",
    response_model=LeagueDraftStateResponse,
)
def get_league_draft_state(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueDraftStateResponse:
    """Return the current shared draft room for league members."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    session = get_current_league_draft_session(
        database=database,
        league_id=league_id,
    )
    if session is not None:
        activate_scheduled_native_draft_if_ready(
            database=database,
            session=session,
            league=league,
        )

    return build_league_draft_state_response(
        database=database,
        league=league,
        session=session,
    )


@router.post(
    "/{league_id}/draft/launch",
    response_model=LeagueDraftLaunchResponse,
)
def launch_league_draft(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueDraftLaunchResponse:
    """Launch or resume the shared league draft as commissioner."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    require_draft_not_started(league)

    commissioner_team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == current_user.id,
        )
    )

    if commissioner_team is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Commissioner team must exist before launching a draft.",
        )

    session = get_current_league_draft_session(
        database=database,
        league_id=league_id,
    )

    if session is None or session.status != "in_progress":
        retire_active_league_draft_sessions(
            database=database,
            league_id=league.id,
        )
        delete_native_league_roster_rows(
            database=database,
            league_id=league.id,
        )
        finalize_unassigned_draft_order(
            database=database,
            league=league,
        )
        validate_and_lock_draft_order(
            database=database,
            league=league,
        )
        session = DraftSession(
            league_id=league.id,
            fantasy_team_id=commissioner_team.id,
            name=f"{league.name} League Draft",
            season=league.season,
            scoring_format=league.scoring_format,
            team_count=league.team_count,
            round_count=league.draft_rounds,
            draft_position=commissioner_team.draft_position or 1,
            draft_type=league.draft_type,
            qb_slots=league.qb_slots,
            rb_slots=league.rb_slots,
            wr_slots=league.wr_slots,
            te_slots=league.te_slots,
            flex_slots=league.flex_slots,
            superflex_slots=league.superflex_slots,
            dst_slots=league.dst_slots,
            bench_slots=league.bench_slots,
            ir_slots=league.ir_slots,
            draft_pick_seconds=league.draft_pick_seconds,
            current_overall_pick=1,
            current_pick_started_at=datetime.now(timezone.utc),
            paused_remaining_seconds=None,
            status="in_progress",
        )
        database.add(
            session,
        )
        database.flush()
        league.active_draft_session_id = session.id
    elif session.current_pick_started_at is None:
        finalize_unassigned_draft_order(
            database=database,
            league=league,
        )
        validate_and_lock_draft_order(
            database=database,
            league=league,
        )
        session.current_pick_started_at = datetime.now(timezone.utc)
        session.paused_remaining_seconds = None

    league.draft_status = "live"
    league.status = "drafting"
    league.draft_order_locked = True
    league.active_draft_session_id = session.id
    database.commit()
    database.refresh(
        session,
    )
    database.refresh(
        league,
    )

    state = build_league_draft_state_response(
        database=database,
        league=league,
        session=session,
    )

    return LeagueDraftLaunchResponse(
        league_id=state.league_id,
        draft_session_id=state.draft_session_id or session.id,
        draft_status=state.draft_status,
        draft_pick_seconds=state.draft_pick_seconds,
        draft_scheduled_at=state.draft_scheduled_at,
        enter_url=state.enter_url
        or build_draft_enter_url(
            league_id=league.id,
            session_id=session.id,
        ),
    )


@router.post(
    "/{league_id}/draft/countdown",
    response_model=LeagueDraftLaunchResponse,
)
def start_league_draft_countdown(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueDraftLaunchResponse:
    """Schedule the shared league draft to begin after a one-minute countdown."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    require_draft_not_started(league)

    commissioner_team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == current_user.id,
        )
    )

    if commissioner_team is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Commissioner team must exist before launching a draft.",
        )

    starts_at = datetime.now(timezone.utc) + timedelta(seconds=60)
    finalize_unassigned_draft_order(
        database=database,
        league=league,
    )
    validate_and_lock_draft_order(
        database=database,
        league=league,
    )
    retire_active_league_draft_sessions(
        database=database,
        league_id=league.id,
    )
    delete_native_league_roster_rows(
        database=database,
        league_id=league.id,
    )
    session = DraftSession(
        league_id=league.id,
        fantasy_team_id=commissioner_team.id,
        name=f"{league.name} League Draft",
        season=league.season,
        scoring_format=league.scoring_format,
        team_count=league.team_count,
        round_count=league.draft_rounds,
        draft_position=commissioner_team.draft_position or 1,
        draft_type=league.draft_type,
        qb_slots=league.qb_slots,
        rb_slots=league.rb_slots,
        wr_slots=league.wr_slots,
        te_slots=league.te_slots,
        flex_slots=league.flex_slots,
        superflex_slots=league.superflex_slots,
        dst_slots=league.dst_slots,
        bench_slots=league.bench_slots,
        ir_slots=league.ir_slots,
        draft_pick_seconds=league.draft_pick_seconds,
        current_overall_pick=1,
        current_pick_started_at=None,
        paused_remaining_seconds=None,
        status="in_progress",
    )
    database.add(
        session,
    )
    database.flush()
    league.active_draft_session_id = session.id

    league.draft_status = "scheduled"
    league.status = "drafting"
    league.draft_scheduled_at = starts_at
    league.draft_order_locked = True

    members = list(
        database.scalars(
            select(LeagueMembership).where(
                LeagueMembership.league_id == league.id,
                LeagueMembership.status == "active",
            )
        ).all()
    )
    for member in members:
        notify(
            database,
            league_id=league.id,
            user_id=member.user_id,
            notification_type="draft_countdown",
            title="Draft countdown started",
            message=f"{league.name} begins drafting in one minute.",
            related_id=session.id,
        )

    database.commit()
    database.refresh(
        session,
    )
    database.refresh(
        league,
    )

    state = build_league_draft_state_response(
        database=database,
        league=league,
        session=session,
    )

    return LeagueDraftLaunchResponse(
        league_id=state.league_id,
        draft_session_id=state.draft_session_id or session.id,
        draft_status=state.draft_status,
        draft_pick_seconds=state.draft_pick_seconds,
        draft_scheduled_at=state.draft_scheduled_at,
        enter_url=state.enter_url
        or build_draft_enter_url(
            league_id=league.id,
            session_id=session.id,
        ),
    )


def finalize_unassigned_draft_order(
    *,
    database: Session,
    league: FantasyLeague,
) -> None:
    """Assign remaining teams when the commissioner starts the draft."""
    teams = list(
        database.scalars(
            select(FantasyTeam).where(
                FantasyTeam.league_id == league.id,
            )
        ).all()
    )
    if len(teams) > league.team_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This league has more teams than its configured capacity.",
        )

    assigned_positions = {
        team.draft_position
        for team in teams
        if team.draft_position is not None
    }
    available_positions = [
        position
        for position in range(1, league.team_count + 1)
        if position not in assigned_positions
    ]
    unassigned_teams = [
        team for team in teams if team.draft_position is None
    ]

    if league.draft_order_type == "custom":
        unassigned_teams.sort(key=lambda team: (team.name.lower(), team.id))
    else:
        unassigned_teams.sort(key=lambda team: team.id)
    if league.draft_order_type == "random":
        SystemRandom().shuffle(unassigned_teams)

    for team, position in zip(unassigned_teams, available_positions):
        team.draft_position = position
    database.flush()


def validate_and_lock_draft_order(
    *,
    database: Session,
    league: FantasyLeague,
) -> None:
    """Require a complete, unique draft order before launching."""
    teams = list(
        database.scalars(
            select(FantasyTeam).where(
                FantasyTeam.league_id == league.id,
            )
        ).all()
    )
    assigned_positions = [
        team.draft_position
        for team in teams
        if team.draft_position is not None
    ]

    if len(assigned_positions) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Draft order needs at least two assigned teams before the draft "
                "can start."
            ),
        )

    if len(assigned_positions) != len(set(assigned_positions)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Draft order contains duplicate spots. Fix the order before "
                "starting the draft."
            ),
        )

    invalid_positions = [
        position
        for position in assigned_positions
        if position < 1 or position > league.team_count
    ]
    if invalid_positions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Draft order contains spots outside the league size. Fix it before "
                "the draft can start."
            ),
        )

    league.draft_order_locked = True


def retire_active_league_draft_sessions(
    *,
    database: Session,
    league_id: int,
) -> None:
    """Mark unfinished draft rooms inactive before creating a fresh room."""
    sessions = list(
        database.scalars(
            select(DraftSession).where(
                DraftSession.league_id == league_id,
                DraftSession.status == "in_progress",
            )
        ).all()
    )

    for session in sessions:
        session.status = "complete"
        session.current_pick_started_at = None
        session.paused_remaining_seconds = None


def require_draft_not_started(league: FantasyLeague) -> None:
    """Keep one draft lifecycle terminal until its draft data is deleted."""
    if league.draft_status == "complete":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This league draft is complete and cannot be started again. "
                "Delete the completed draft before creating a replacement."
            ),
        )
    if league.draft_status != "unscheduled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This league draft has already started. Open the existing draft room.",
        )


@router.get(
    "/{league_id}/my-team",
    response_model=FantasyTeamDetailResponse,
)
def get_my_team(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> FantasyTeamDetailResponse:
    """Return the authenticated user's team in one native league."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == current_user.id,
        )
    )

    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No team is assigned to the authenticated user in this league.",
        )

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
    "/{league_id}/members",
    response_model=list[LeagueMemberResponse],
)
def list_league_members(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> list[LeagueMemberResponse]:
    """Return active league members and their owned teams."""
    try:
        get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return build_league_member_responses(
        database=database,
        league_id=league_id,
    )


@router.patch(
    "/{league_id}/draft-order",
    response_model=list[LeagueMemberResponse],
)
def update_league_draft_order(
    league_id: int,
    payload: LeagueDraftOrderUpdate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> list[LeagueMemberResponse]:
    """Replace draft positions for a native league as commissioner."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if league.draft_order_locked or league.draft_status in {
        "live",
        "complete",
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft order is locked for this league.",
        )

    invalid_positions = [
        item.draft_position
        for item in payload.teams
        if item.draft_position > league.team_count
    ]
    if invalid_positions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft order contains spots outside the league size.",
        )

    league_teams = list(
        database.scalars(
            select(FantasyTeam).where(
                FantasyTeam.league_id == league_id,
            )
        ).all()
    )
    teams_by_id = {
        team.id: team
        for team in league_teams
    }
    missing_team_ids = [
        item.team_id
        for item in payload.teams
        if item.team_id not in teams_by_id
    ]
    if missing_team_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft order contains teams outside this league.",
        )

    payload_team_ids = {
        item.team_id
        for item in payload.teams
    }
    omitted_team_names = [
        team.name
        for team in league_teams
        if team.id not in payload_team_ids
    ]
    if omitted_team_names:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft order must include every team in this league.",
        )

    try:
        for team in league_teams:
            team.draft_position = None
        database.flush()

        for item in payload.teams:
            teams_by_id[item.team_id].draft_position = item.draft_position

        league.draft_order_type = "custom"
        database.commit()
    except IntegrityError as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft order could not be saved. Check for duplicate spots.",
        ) from exc

    return build_league_member_responses(
        database=database,
        league_id=league_id,
    )


def build_league_member_responses(
    *,
    database: Session,
    league_id: int,
) -> list[LeagueMemberResponse]:
    """Return active members plus ownerless teams used by league gameplay."""
    statement = (
        select(LeagueMembership, User, FantasyTeam)
        .join(User, User.id == LeagueMembership.user_id)
        .outerjoin(
            FantasyTeam,
            (FantasyTeam.league_id == LeagueMembership.league_id)
            & (FantasyTeam.user_id == LeagueMembership.user_id),
        )
        .where(
            LeagueMembership.league_id == league_id,
            LeagueMembership.status == "active",
        )
        .order_by(
            LeagueMembership.role.asc(),
            User.display_name.asc(),
        )
    )

    member_responses = [
        LeagueMemberResponse(
            user_id=user.id,
            display_name=user.display_name,
            email=user.email,
            role=membership.role,
            status=membership.status,
            team_id=team.id if team else None,
            team_name=team.name if team else None,
            draft_position=team.draft_position if team else None,
        )
        for membership, user, team in database.execute(statement).all()
    ]

    ownerless_teams = list(
        database.scalars(
            select(FantasyTeam)
            .where(
                FantasyTeam.league_id == league_id,
                FantasyTeam.user_id.is_(None),
            )
            .order_by(FantasyTeam.name.asc(), FantasyTeam.id.asc())
        ).all()
    )
    member_responses.extend(
        LeagueMemberResponse(
            user_id=None,
            display_name=team.owner_name or "No manager",
            email=None,
            role="member",
            status="active",
            team_id=team.id,
            team_name=team.name,
            draft_position=team.draft_position,
        )
        for team in ownerless_teams
    )
    return member_responses


@router.get(
    "/{league_id}/requests",
    response_model=list[LeagueCommissionerRequestResponse],
)
def list_commissioner_requests(
    league_id: int,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> list[LeagueCommissionerRequestResponse]:
    """Return requests visible to the current league member."""
    try:
        membership = require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc

    statement = (
        select(LeagueCommissionerRequest, User)
        .join(User, User.id == LeagueCommissionerRequest.user_id)
        .where(LeagueCommissionerRequest.league_id == league_id)
        .order_by(
            LeagueCommissionerRequest.created_at.desc(),
        )
    )

    if membership.role != "commissioner":
        statement = statement.where(
            LeagueCommissionerRequest.user_id
            == current_user.id
        )

    return [
        build_commissioner_request_response(
            request=request,
            user=user,
        )
        for request, user in database.execute(statement).all()
    ]


@router.post(
    "/{league_id}/requests",
    response_model=LeagueCommissionerRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_commissioner_request(
    league_id: int,
    payload: LeagueCommissionerRequestCreate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueCommissionerRequestResponse:
    """Create a member request for commissioner review."""
    try:
        require_membership(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this league.",
        ) from exc

    request = LeagueCommissionerRequest(
        league_id=league_id,
        user_id=current_user.id,
        request_type=payload.request_type,
        title=payload.title.strip(),
        message=payload.message.strip(),
        status="open",
    )
    database.add(
        request,
    )
    database.commit()
    database.refresh(
        request,
    )

    return build_commissioner_request_response(
        request=request,
        user=current_user,
    )


@router.patch(
    "/{league_id}/requests/{request_id}",
    response_model=LeagueCommissionerRequestResponse,
)
def update_commissioner_request(
    league_id: int,
    request_id: int,
    payload: LeagueCommissionerRequestUpdate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueCommissionerRequestResponse:
    """Resolve a member request as commissioner."""
    try:
        require_commissioner(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc

    request = database.get(
        LeagueCommissionerRequest,
        request_id,
    )
    if (
        request is None
        or request.league_id != league_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commissioner request was not found.",
        )

    request.status = payload.status
    request.commissioner_response = payload.commissioner_response
    if payload.status in {"approved", "declined", "closed"}:
        request.resolved_by_user_id = current_user.id
        request.resolved_at = datetime.now(timezone.utc)

    database.commit()
    database.refresh(
        request,
    )

    request_user = database.get(
        User,
        request.user_id,
    )
    return build_commissioner_request_response(
        request=request,
        user=request_user,
    )


@router.post(
    "/{league_id}/invitations",
    response_model=LeagueInvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_league_member(
    league_id: int,
    payload: LeagueInvitationCreate,
    database: Session = Depends(
        get_db
    ),
    current_user: User = Depends(
        get_current_user
    ),
) -> LeagueInvitationResponse:
    """Create a temporary token-backed league invitation."""
    try:
        league = get_fantasy_league(
            database=database,
            league_id=league_id,
        )
        invitation = create_invitation(
            database=database,
            league_id=league_id,
            invited_by_user_id=current_user.id,
            email=str(payload.email),
            role=payload.role,
        )
    except (MembershipNotFoundError, LeagueNotFoundError) as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Commissioner access is required.",
        ) from exc
    except (
        DuplicateMembershipError,
        DuplicatePendingInvitationError,
        LeagueInvitationError,
    ) as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    invite_url = build_invite_url(
        invitation.token,
    )
    email_result = InvitationEmailResult(
        status="not_attempted",
    )

    if payload.send_email:
        email_result = send_league_invitation_email(
            email=invitation.email,
            invite_url=invite_url,
            league_name=league.name,
            invited_by=current_user.display_name,
        )

    invited_user = database.scalar(
        select(User).where(User.email == invitation.email)
    )
    if invited_user is not None:
        notify(
            database,
            league_id=league.id,
            user_id=invited_user.id,
            notification_type="league_invite",
            title="League invitation",
            message=f"{current_user.display_name} invited you to {league.name}.",
            related_id=invitation.id,
        )
        database.commit()

    return build_invitation_response(
        invitation,
        include_token=True,
        invite_url=invite_url,
        email_delivery_status=email_result.status,
        email_delivery_detail=email_result.detail,
    )


def build_native_league_response(
    *,
    league: FantasyLeague,
    membership: LeagueMembership | None,
) -> NativeFantasyLeagueResponse:
    """Build a native league response with current user's membership role."""
    data = FantasyLeagueResponse.model_validate(league).model_dump()
    data["commissioner_user_id"] = league.commissioner_user_id
    data["current_user_role"] = membership.role if membership else None
    data["current_user_membership_status"] = (
        membership.status if membership else None
    )

    return NativeFantasyLeagueResponse(**data)


def build_invitation_response(
    invitation: LeagueInvitation,
    *,
    include_token: bool,
    invite_url: str | None = None,
    email_delivery_status: str = "not_attempted",
    email_delivery_detail: str | None = None,
) -> LeagueInvitationResponse:
    """Build invitation API output."""
    return LeagueInvitationResponse(
        id=invitation.id,
        league_id=invitation.league_id,
        email=invitation.email,
        role=invitation.role,
        status=invitation.status,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        token=invitation.token if include_token else None,
        invite_url=invite_url,
        email_delivery_status=email_delivery_status,
        email_delivery_detail=email_delivery_detail,
        temporary_token_visible=include_token,
    )


def get_current_league_draft_session(
    *,
    database: Session,
    league_id: int,
) -> DraftSession | None:
    """Return the one server-authoritative shared league draft session."""
    league = database.get(FantasyLeague, league_id)
    if league is None:
        return None

    if league.active_draft_session_id is not None:
        active = database.get(DraftSession, league.active_draft_session_id)
        if active is not None and active.league_id == league_id:
            return active
        league.active_draft_session_id = None

    active_sessions = list(database.scalars(
        select(DraftSession)
        .where(
            DraftSession.league_id == league_id,
            DraftSession.status == "in_progress",
        )
        .order_by(
            DraftSession.updated_at.desc(),
        )
    ).all())
    if active_sessions:
        authoritative = active_sessions[0]
        for stale_session in active_sessions[1:]:
            stale_session.status = "complete"
            stale_session.current_pick_started_at = None
        league.active_draft_session_id = authoritative.id
        database.commit()
        return authoritative

    if league.draft_status == "complete":
        completed = database.scalar(
            select(DraftSession)
            .where(
                DraftSession.league_id == league_id,
                DraftSession.status == "complete",
            )
            .order_by(DraftSession.updated_at.desc())
        )
        if completed is not None:
            league.active_draft_session_id = completed.id
            database.commit()
        return completed
    return None


def build_league_draft_state_response(
    *,
    database: Session,
    league: FantasyLeague,
    session: DraftSession | None,
) -> LeagueDraftStateResponse:
    """Build current league draft state response."""
    current_overall_pick: int | None = None
    current_round: int | None = None
    current_pick_in_round: int | None = None
    current_draft_spot: int | None = None
    current_team_id: int | None = None
    current_team_name: str | None = None
    current_manager_name: str | None = None
    enter_url = (
        build_draft_enter_url(
            league_id=league.id,
            session_id=session.id,
        )
        if session is not None
        else None
    )
    if session is not None:
        pick_state = calculate_pick_state(
            session,
        )
        current_overall_pick = pick_state.overall_pick
        current_round = pick_state.current_round
        current_pick_in_round = pick_state.pick_in_round
        current_draft_spot = pick_state.team_currently_selecting

        if current_draft_spot is not None:
            current_team = database.scalar(
                select(FantasyTeam).where(
                    FantasyTeam.league_id == league.id,
                    FantasyTeam.draft_position == current_draft_spot,
                )
            )
            if current_team is not None:
                current_team_id = current_team.id
                current_team_name = current_team.name
                manager = None
                if current_team.user_id is not None:
                    manager = database.get(
                        User,
                        current_team.user_id,
                    )
                current_manager_name = (
                    manager.display_name
                    if manager is not None
                    else current_team.owner_name
                )

    return LeagueDraftStateResponse(
        league_id=league.id,
        draft_session_id=session.id if session else None,
        draft_status=league.draft_status,
        draft_pick_seconds=league.draft_pick_seconds,
        draft_scheduled_at=league.draft_scheduled_at,
        enter_url=enter_url,
        current_overall_pick=current_overall_pick,
        current_round=current_round,
        current_pick_in_round=current_pick_in_round,
        current_draft_spot=current_draft_spot,
        current_team_id=current_team_id,
        current_team_name=current_team_name,
        current_manager_name=current_manager_name,
    )


def build_draft_enter_url(
    *,
    league_id: int,
    session_id: int,
) -> str:
    """Build the frontend URL for the shared Draft Assistant session."""
    return f"/leagues/{league_id}/draft/{session_id}"


def build_commissioner_request_response(
    *,
    request: LeagueCommissionerRequest,
    user: User | None,
) -> LeagueCommissionerRequestResponse:
    """Build API output for one commissioner request."""
    return LeagueCommissionerRequestResponse(
        id=request.id,
        league_id=request.league_id,
        user_id=request.user_id,
        display_name=user.display_name if user else None,
        request_type=request.request_type,
        title=request.title,
        message=request.message,
        status=request.status,
        commissioner_response=request.commissioner_response,
        resolved_by_user_id=request.resolved_by_user_id,
        resolved_at=request.resolved_at,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def build_invite_url(
    token: str,
) -> str:
    """Build the browser URL a manager uses to join a league."""

    app_url = settings.FANTASY_IQ_APP_URL.rstrip("/")

    return f"{app_url}/join/{token}"
