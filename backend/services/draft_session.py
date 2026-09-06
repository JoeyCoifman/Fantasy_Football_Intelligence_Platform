"""Persistence and workflow helpers for live draft sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fastapi import HTTPException

from api.routes.analytics_helpers import (
    count_games,
    scoring_column,
    season_filters,
    sum_column,
)
from models.draft_pick import DraftPick
from models.draft_session import DraftSession
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from models.player_projection_2026 import PlayerProjection2026
from models.user import User
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.draft_assistant import (
    DraftBoardPlayer,
    DraftBoardResponse,
    DraftPickCreate,
    DraftPickResponse,
    DraftPickState,
    DraftLeagueTeamGrade,
    DraftRecommendationResponse,
    DraftRosterSlot,
    DraftRosterSummary,
    DraftSessionCreate,
    DraftSessionDetailResponse,
    DraftSessionListResponse,
    DraftSessionSummary,
)
from services.draft_assistant import (
    SINGLE_ROSTER_SPECIALIST_POSITIONS,
    SUPPORTED_DRAFT_POSITIONS,
    build_draft_board_response,
    build_draft_board_player,
    build_draft_recommendation_response,
    calculate_position_needs,
    load_roster_context,
    normalize_position,
)
from services.analytics_engine import (
    LeagueAnalyticsConfig,
    build_bench_slots,
    build_starter_requirements,
    build_starter_slots,
    get_league_analytics_config,
)
from services.analytics_engine import AnalyticsService
from services.player_projection_service import (
    fetch_player_projection_map,
    is_2026_ppr_projection_context,
)
from services.league_membership_service import (
    MembershipNotFoundError,
    require_membership,
)
from services.league_season import record_activity, reset_league_season_data
from services.team_defenses import (
    get_or_create_team_defense_player,
    parse_team_defense_id,
)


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

ROSTER_SLOTS = (
    *STARTER_SLOTS,
    *BENCH_SLOTS,
)


@dataclass(frozen=True)
class NativeDraftUserContext:
    """Authenticated user context for a native league draft session."""

    league: FantasyLeague
    team: FantasyTeam
    is_commissioner: bool


def create_draft_session(
    *,
    database: Session,
    payload: DraftSessionCreate,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Create a persisted live draft session."""
    if not isinstance(user_id, UUID):
        user_id = None
    if payload.use_existing_fantasy_team:
        if payload.fantasy_team_id is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "fantasy_team_id is required when using an existing "
                    "Fantasy IQ team."
                ),
            )

        fantasy_team = database.get(
            FantasyTeam,
            payload.fantasy_team_id,
        )

        if fantasy_team is None:
            raise HTTPException(
                status_code=404,
                detail="Fantasy team not found.",
            )

        league = database.get(
            FantasyLeague,
            fantasy_team.league_id,
        )
        if is_native_fantasy_iq_league(
            league,
        ):
            if user_id is None:
                raise HTTPException(
                    status_code=401,
                    detail="Authentication required for league drafts.",
                )
            try:
                require_membership(
                    database=database,
                    league_id=league.id,
                    user_id=user_id,
                )
            except MembershipNotFoundError as exc:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this league.",
                ) from exc

            if fantasy_team.user_id != user_id:
                raise HTTPException(
                    status_code=403,
                    detail="You can only start a league draft for your team.",
                )

            payload_draft_position = (
                fantasy_team.draft_position
                or payload.draft_position
            )
        else:
            payload_draft_position = payload.draft_position

        league_id = fantasy_team.league_id
        fantasy_team_id = fantasy_team.id
    else:
        league_id = None
        fantasy_team_id = None
        payload_draft_position = payload.draft_position

    session = DraftSession(
        owner_user_id=user_id,
        league_id=league_id,
        fantasy_team_id=fantasy_team_id,
        name=payload.name
        or f"{payload.league_name} Draft",
        season=payload.season,
        scoring_format=payload.scoring_format,
        team_count=payload.team_count,
        round_count=payload.round_count,
        draft_position=payload_draft_position,
        draft_type=payload.draft_type,
        qb_slots=payload.qb_slots,
        rb_slots=payload.rb_slots,
        wr_slots=payload.wr_slots,
        te_slots=payload.te_slots,
        flex_slots=payload.flex_slots,
        superflex_slots=payload.superflex_slots,
        dst_slots=payload.dst_slots,
        bench_slots=payload.bench_slots,
        ir_slots=payload.ir_slots,
        draft_pick_seconds=payload.draft_pick_seconds,
        current_overall_pick=1,
        current_pick_started_at=datetime.now(timezone.utc),
        paused_remaining_seconds=None,
        status="in_progress",
    )

    database.add(session)
    commit_or_400(
        database,
        "Draft session could not be created.",
    )
    database.refresh(session)

    return build_draft_session_detail(
        database=database,
        session=session,
        user_id=user_id,
    )


def list_resumable_draft_sessions(
    *,
    database: Session,
    user_id: UUID,
) -> DraftSessionListResponse:
    """Return unfinished draft sessions."""
    statement = (
        select(DraftSession)
        .where(
            DraftSession.status == "in_progress",
            DraftSession.owner_user_id == user_id,
        )
        .order_by(DraftSession.updated_at.desc())
    )

    sessions: list[DraftSessionSummary] = []

    for session in database.scalars(statement).all():
        league = (
            database.get(
                FantasyLeague,
                session.league_id,
            )
            if session.league_id is not None
            else None
        )

        if is_native_fantasy_iq_league(league):
            continue

        sessions.append(
            DraftSessionSummary.model_validate(session)
        )

    return DraftSessionListResponse(sessions=sessions)


def require_draft_session(
    *,
    database: Session,
    draft_session_id: int,
    for_update: bool = False,
) -> DraftSession:
    """Return a draft session or raise 404."""
    if for_update:
        session = database.scalar(
            select(DraftSession)
            .where(DraftSession.id == draft_session_id)
            .with_for_update()
        )
    else:
        session = database.get(
            DraftSession,
            draft_session_id,
        )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Draft session not found.",
        )

    return session


def get_draft_session_detail(
    *,
    database: Session,
    draft_session_id: int,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Load a complete persisted draft session."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
    )
    if session.league_id is not None:
        league = database.get(FantasyLeague, session.league_id)
        if (
            league is not None
            and league.active_draft_session_id is not None
            and league.active_draft_session_id != session.id
        ):
            authoritative = database.get(
                DraftSession,
                league.active_draft_session_id,
            )
            if authoritative is not None:
                session = authoritative

    return build_draft_session_detail(
        database=database,
        session=session,
        user_id=user_id,
    )


def record_draft_pick(
    *,
    database: Session,
    draft_session_id: int,
    payload: DraftPickCreate,
    include_analysis: bool = True,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Record the current pick and advance the draft."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
        for_update=True,
    )
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None:
        return record_native_league_draft_pick(
            database=database,
            session=session,
            payload=payload,
            user_id=user_id,
            context=native_context,
            include_analysis=include_analysis,
        )

    if session.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail="This draft session is not in progress.",
        )

    pick_state = calculate_pick_state(session)

    if pick_state.is_complete:
        raise HTTPException(
            status_code=400,
            detail="This draft is already complete.",
        )

    if payload.is_user_pick and not pick_state.is_user_turn:
        raise HTTPException(
            status_code=400,
            detail="It is not currently your draft turn.",
        )

    player = database.get(
        Player,
        payload.player_id,
    )

    if player is None:
        player = get_or_create_team_defense_player(
            database=database,
            player_id=payload.player_id,
        )

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    if player_already_drafted(
        database=database,
        draft_session_id=session.id,
        player_id=payload.player_id,
    ):
        raise HTTPException(
            status_code=400,
            detail="That player has already been recorded in this draft.",
        )

    drafting_team_position = (
        pick_state.team_currently_selecting
        or session.draft_position
    )
    normalized_player_position = normalize_position(
        player.position,
    )

    if (
        normalized_player_position
        in SINGLE_ROSTER_SPECIALIST_POSITIONS
        and draft_team_has_position(
            database=database,
            draft_session_id=session.id,
            drafting_team_position=drafting_team_position,
            position=normalized_player_position,
        )
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Fantasy teams can only draft "
                f"one {normalized_player_position}."
            ),
        )

    roster_slot = None
    if (
        payload.is_user_pick
        and session.fantasy_team_id is not None
    ):
        roster_slot = find_best_open_roster_slot(
            database=database,
            session=session,
            player=player,
        )

        if roster_slot is None:
            raise HTTPException(
                status_code=400,
                detail="Your fantasy roster has no valid open slot.",
            )

    pick = DraftPick(
        draft_session_id=session.id,
        overall_pick=pick_state.overall_pick,
        round=pick_state.current_round,
        pick_in_round=pick_state.pick_in_round,
        drafting_team_position=drafting_team_position,
        player_id=payload.player_id,
        is_user_pick=payload.is_user_pick,
    )
    database.add(pick)

    if payload.is_user_pick and roster_slot is not None:
        database.add(
            FantasyRosterPlayer(
                league_id=session.league_id,
                fantasy_team_id=session.fantasy_team_id,
                player_id=payload.player_id,
                roster_slot=roster_slot,
                is_starter=is_session_starter_slot(
                    roster_slot,
                    get_session_starter_slots(
                        database=database,
                        session=session,
                    ),
                ),
            )
        )

    session.current_overall_pick += 1
    session.current_pick_started_at = (
        datetime.now(timezone.utc)
        if include_analysis
        else None
    )
    session.paused_remaining_seconds = None
    if session.current_overall_pick > total_draft_picks(session):
        session.status = "complete"
        session.current_pick_started_at = None

    commit_or_400(
        database,
        "Draft pick could not be recorded.",
    )
    database.refresh(session)

    detail = build_draft_session_detail(
        database=database,
        session=session,
        include_analysis=include_analysis,
    )
    return start_next_pick_clock_for_fast_response(
        database=database,
        session=session,
        detail=detail,
        include_analysis=include_analysis,
    )


def record_native_league_draft_pick(
    *,
    database: Session,
    session: DraftSession,
    payload: DraftPickCreate,
    user_id: UUID | None,
    context: NativeDraftUserContext,
    include_analysis: bool = True,
) -> DraftSessionDetailResponse:
    """Record one authenticated pick for a native league draft."""
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required for league drafts.",
        )

    if session.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail="This draft session is not in progress.",
        )

    activate_scheduled_native_draft_if_ready(
        database=database,
        session=session,
        league=context.league,
    )
    if context.league.draft_status == "scheduled":
        raise HTTPException(
            status_code=400,
            detail="The draft countdown is still running.",
        )
    if context.league.draft_status != "live":
        raise HTTPException(
            status_code=400,
            detail="This league draft is not live.",
        )

    advance_unassigned_native_draft_spots(
        database=database,
        session=session,
        league=context.league,
    )

    pick_state = calculate_pick_state(
        session,
        draft_position=context.team.draft_position,
    )

    if pick_state.is_complete:
        raise HTTPException(
            status_code=400,
            detail="This draft is already complete.",
        )

    current_draft_position = pick_state.team_currently_selecting
    if current_draft_position is None:
        raise HTTPException(
            status_code=400,
            detail="No team is currently on the clock.",
        )

    current_team = get_native_team_by_draft_position(
        database=database,
        league_id=context.league.id,
        draft_position=current_draft_position,
    )
    if current_team is None:
        raise HTTPException(
            status_code=400,
            detail="The team on the clock does not have an assigned roster.",
        )

    if current_team.id != context.team.id:
        raise HTTPException(
            status_code=403,
            detail="It is not currently your draft turn.",
        )

    if not payload.is_user_pick:
        raise HTTPException(
            status_code=403,
            detail="League draft picks must be made by the team on the clock.",
        )

    player = database.get(
        Player,
        payload.player_id,
    )
    if player is None:
        player = get_or_create_team_defense_player(
            database=database,
            player_id=payload.player_id,
        )

    if player is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found.",
        )

    if player_already_drafted(
        database=database,
        draft_session_id=session.id,
        player_id=payload.player_id,
    ):
        raise HTTPException(
            status_code=400,
            detail="That player has already been recorded in this draft.",
        )

    normalized_player_position = normalize_position(
        player.position,
    )
    if (
        normalized_player_position
        in SINGLE_ROSTER_SPECIALIST_POSITIONS
        and draft_team_has_position(
            database=database,
            draft_session_id=session.id,
            drafting_team_position=current_draft_position,
            position=normalized_player_position,
        )
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Fantasy teams can only draft "
                f"one {normalized_player_position}."
            ),
        )

    roster_slot = find_best_open_roster_slot(
        database=database,
        session=session,
        player=player,
        fantasy_team_id=current_team.id,
    )
    if roster_slot is None:
        raise HTTPException(
            status_code=400,
            detail="That fantasy roster has no valid open slot.",
        )

    database.add(
        DraftPick(
            draft_session_id=session.id,
            overall_pick=pick_state.overall_pick,
            round=pick_state.current_round,
            pick_in_round=pick_state.pick_in_round,
            drafting_team_position=current_draft_position,
            fantasy_team_id=current_team.id,
            selected_by_user_id=user_id,
            player_id=payload.player_id,
            is_user_pick=current_team.id == context.team.id,
        )
    )
    database.add(
        FantasyRosterPlayer(
            league_id=context.league.id,
            fantasy_team_id=current_team.id,
            player_id=payload.player_id,
            roster_slot=roster_slot,
            is_starter=is_session_starter_slot(
                roster_slot,
                get_session_starter_slots(
                    database=database,
                    session=session,
                ),
            ),
        )
    )
    record_activity(
        database,
        league_id=context.league.id,
        transaction_type="draft_pick",
        actor_user_id=user_id,
        team_id=current_team.id,
        player_id=payload.player_id,
        summary=(
            f"{current_team.name} drafted {player.display_name} "
            f"with pick {pick_state.overall_pick}."
        ),
        details={
            "draft_session_id": session.id,
            "overall_pick": pick_state.overall_pick,
            "round": pick_state.current_round,
            "is_autodraft": False,
        },
    )

    session.current_overall_pick += 1
    session.current_pick_started_at = (
        datetime.now(timezone.utc)
        if include_analysis
        else None
    )
    session.paused_remaining_seconds = None
    if session.current_overall_pick > total_draft_picks(session):
        session.status = "complete"
        session.current_pick_started_at = None
        context.league.draft_status = "complete"
        context.league.status = "active"

    commit_or_400(
        database,
        "Draft pick could not be recorded.",
    )
    database.refresh(session)

    detail = build_draft_session_detail(
        database=database,
        session=session,
        include_analysis=include_analysis,
        user_id=user_id,
    )
    return start_next_pick_clock_for_fast_response(
        database=database,
        session=session,
        detail=detail,
        include_analysis=include_analysis,
    )


def process_expired_native_autopick(
    *,
    database: Session,
    session: DraftSession,
    league: FantasyLeague,
) -> bool:
    """Auto-draft the highest valued valid player when the clock expires."""
    advance_unassigned_native_draft_spots(
        database=database,
        session=session,
        league=league,
    )
    if (
        session.status != "in_progress"
        or league.draft_status != "live"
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

    pick_state = calculate_pick_state(session)
    if (
        pick_state.is_complete
        or pick_state.team_currently_selecting is None
    ):
        return False

    current_team = get_native_team_by_draft_position(
        database=database,
        league_id=league.id,
        draft_position=pick_state.team_currently_selecting,
    )
    if current_team is None:
        return bool(
            advance_unassigned_native_draft_spots(
                database=database,
                session=session,
                league=league,
            )
        )

    player = select_autodraft_player(
        database=database,
        session=session,
        league=league,
        fantasy_team=current_team,
        pick_state=pick_state,
    )
    if player is None:
        skip_unfillable_native_draft_pick(
            database=database,
            session=session,
            league=league,
            fantasy_team=current_team,
            reason="No legal player was available for auto-draft.",
        )
        return True

    roster_slot = find_best_open_roster_slot(
        database=database,
        session=session,
        player=player,
        fantasy_team_id=current_team.id,
    )
    if roster_slot is None:
        skip_unfillable_native_draft_pick(
            database=database,
            session=session,
            league=league,
            fantasy_team=current_team,
            reason="The team had no legal open roster slot.",
        )
        return True

    database.add(
        DraftPick(
            draft_session_id=session.id,
            overall_pick=pick_state.overall_pick,
            round=pick_state.current_round,
            pick_in_round=pick_state.pick_in_round,
            drafting_team_position=pick_state.team_currently_selecting,
            fantasy_team_id=current_team.id,
            selected_by_user_id=league.commissioner_user_id,
            player_id=player.gsis_id,
            is_user_pick=False,
            is_autodraft=True,
        )
    )
    database.add(
        FantasyRosterPlayer(
            league_id=league.id,
            fantasy_team_id=current_team.id,
            player_id=player.gsis_id,
            roster_slot=roster_slot,
            is_starter=is_session_starter_slot(
                roster_slot,
                get_session_starter_slots(
                    database=database,
                    session=session,
                ),
            ),
        )
    )
    record_activity(
        database,
        league_id=league.id,
        transaction_type="draft_pick",
        actor_user_id=league.commissioner_user_id,
        team_id=current_team.id,
        player_id=player.gsis_id,
        summary=(
            f"{current_team.name} auto-drafted {player.display_name} "
            f"with pick {pick_state.overall_pick}."
        ),
        details={
            "draft_session_id": session.id,
            "overall_pick": pick_state.overall_pick,
            "round": pick_state.current_round,
            "is_autodraft": True,
        },
    )

    session.current_overall_pick += 1
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    if session.current_overall_pick > total_draft_picks(session):
        session.status = "complete"
        session.current_pick_started_at = None
        league.draft_status = "complete"
        league.status = "active"

    database.commit()
    database.refresh(session)
    database.refresh(league)
    return True


def advance_unassigned_native_draft_spots(
    *,
    database: Session,
    session: DraftSession,
    league: FantasyLeague,
    commit: bool = True,
) -> int:
    """Skip empty league draft spots without creating players or fake picks."""
    if session.status != "in_progress" or league.draft_status != "live":
        return 0

    skipped = 0
    max_picks = total_draft_picks(session)
    while session.current_overall_pick <= max_picks:
        pick_state = calculate_pick_state(session)
        if pick_state.team_currently_selecting is None:
            break
        current_team = get_native_team_by_draft_position(
            database=database,
            league_id=league.id,
            draft_position=pick_state.team_currently_selecting,
        )
        if current_team is not None:
            break
        session.current_overall_pick += 1
        skipped += 1

    if skipped == 0:
        return 0

    if session.current_overall_pick > max_picks:
        session.status = "complete"
        session.current_pick_started_at = None
        session.paused_remaining_seconds = None
        league.draft_status = "complete"
        league.status = "active"
        league.active_draft_session_id = session.id
    else:
        session.current_pick_started_at = datetime.now(timezone.utc)
        session.paused_remaining_seconds = None

    if commit:
        database.commit()
        database.refresh(session)
        database.refresh(league)
    else:
        database.flush()
    return skipped


def skip_unfillable_native_draft_pick(
    *,
    database: Session,
    session: DraftSession,
    league: FantasyLeague,
    fantasy_team: FantasyTeam,
    reason: str,
) -> None:
    """Advance an expired assigned pick that cannot produce a legal selection."""
    pick_state = calculate_pick_state(session)
    record_activity(
        database,
        league_id=league.id,
        transaction_type="draft_pick_skipped",
        actor_user_id=league.commissioner_user_id,
        team_id=fantasy_team.id,
        summary=(
            f"{fantasy_team.name} could not make pick "
            f"{pick_state.overall_pick}; the draft advanced."
        ),
        details={
            "draft_session_id": session.id,
            "overall_pick": pick_state.overall_pick,
            "round": pick_state.current_round,
            "reason": reason,
        },
    )
    session.current_overall_pick += 1
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    advance_unassigned_native_draft_spots(
        database=database,
        session=session,
        league=league,
        commit=False,
    )
    if session.current_overall_pick > total_draft_picks(session):
        session.status = "complete"
        session.current_pick_started_at = None
        league.draft_status = "complete"
        league.status = "active"
        league.active_draft_session_id = session.id
    database.commit()
    database.refresh(session)
    database.refresh(league)


def start_next_pick_clock_for_fast_response(
    *,
    database: Session,
    session: DraftSession,
    detail: DraftSessionDetailResponse,
    include_analysis: bool,
) -> DraftSessionDetailResponse:
    """Start the next pick clock after the fast pick response is ready."""
    if include_analysis or session.status != "in_progress":
        return detail

    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    database.commit()
    database.refresh(session)
    detail.session = DraftSessionSummary.model_validate(session)
    return detail


def activate_scheduled_native_draft_if_ready(
    *,
    database: Session,
    session: DraftSession,
    league: FantasyLeague,
    now: datetime | None = None,
) -> bool:
    """Move a scheduled native draft to live once its countdown expires."""
    if (
        session.status != "in_progress"
        or league.draft_status != "scheduled"
        or league.draft_scheduled_at is None
    ):
        return False

    current_time = now or datetime.now(timezone.utc)
    scheduled_at = league.draft_scheduled_at
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

    if current_time < scheduled_at:
        return False

    league.draft_status = "live"
    league.status = "drafting"
    session.current_pick_started_at = current_time
    session.paused_remaining_seconds = None
    database.commit()
    database.refresh(session)
    database.refresh(league)
    return True


def select_autodraft_player(
    *,
    database: Session,
    session: DraftSession,
    league: FantasyLeague,
    fantasy_team: FantasyTeam,
    pick_state: DraftPickState,
) -> Player | None:
    """Return the highest draft-score candidate who fits the team."""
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
        draft_round=pick_state.current_round,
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
            player = get_or_create_team_defense_player(
                database=database,
                player_id=candidate.player_id,
            )
        if player is None:
            continue

        normalized_player_position = normalize_position(
            player.position,
        )
        if (
            normalized_player_position
            in SINGLE_ROSTER_SPECIALIST_POSITIONS
            and draft_team_has_position(
                database=database,
                draft_session_id=session.id,
                drafting_team_position=(
                    pick_state.team_currently_selecting
                    or 0
                ),
                position=normalized_player_position,
            )
        ):
            continue

        if (
            find_best_open_roster_slot(
                database=database,
                session=session,
                player=player,
                fantasy_team_id=fantasy_team.id,
            )
            is not None
        ):
            return player

    return select_projected_autodraft_player(
        database=database,
        session=session,
        fantasy_team=fantasy_team,
        drafted_player_ids=set(drafted_player_ids),
    )


def select_projected_autodraft_player(
    *,
    database: Session,
    session: DraftSession,
    fantasy_team: FantasyTeam,
    drafted_player_ids: set[str],
) -> Player | None:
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
            find_best_open_roster_slot(
                database=database,
                session=session,
                player=player,
                fantasy_team_id=fantasy_team.id,
            )
            is not None
        ):
            return player

    return None


def undo_latest_draft_pick(
    *,
    database: Session,
    draft_session_id: int,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Undo the latest recorded pick."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
    )
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None and not native_context.is_commissioner:
        raise HTTPException(
            status_code=403,
            detail="Commissioner access is required.",
        )
    pick = latest_pick(
        database=database,
        draft_session_id=session.id,
    )

    if pick is None:
        raise HTTPException(
            status_code=400,
            detail="There are no draft picks to undo.",
        )

    roster_team_id = (
        pick.fantasy_team_id
        if native_context is not None
        else session.fantasy_team_id
    )
    if roster_team_id is not None:
        roster_player = database.scalar(
            select(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id == roster_team_id,
                FantasyRosterPlayer.player_id
                == pick.player_id,
            )
        )

        if roster_player is not None:
            database.delete(roster_player)

    session.current_overall_pick = pick.overall_pick
    session.status = "in_progress"
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    database.delete(pick)
    database.commit()
    database.refresh(session)

    return build_draft_session_detail(
        database=database,
        session=session,
        user_id=user_id,
    )


def reset_draft_session(
    *,
    database: Session,
    draft_session_id: int,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Clear all picks and reset the draft session."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
    )
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None and not native_context.is_commissioner:
        raise HTTPException(
            status_code=403,
            detail="Commissioner access is required.",
        )
    if native_context is not None:
        reset_league_season_data(database, native_context.league.id)

    roster_rows = database.execute(
        select(
            DraftPick.fantasy_team_id,
            DraftPick.player_id,
        ).where(
            DraftPick.draft_session_id == session.id,
            DraftPick.fantasy_team_id.is_not(None),
        )
    ).all()
    user_player_ids = list(
        database.scalars(
            select(DraftPick.player_id).where(
                DraftPick.draft_session_id == session.id,
                DraftPick.is_user_pick.is_(True),
            )
        ).all()
    )

    database.execute(
        delete(DraftPick).where(
            DraftPick.draft_session_id == session.id,
        )
    )

    if session.fantasy_team_id is not None and user_player_ids:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id
                == session.fantasy_team_id,
                FantasyRosterPlayer.player_id.in_(
                    user_player_ids,
                ),
            )
        )
    for fantasy_team_id, player_id in roster_rows:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id == fantasy_team_id,
                FantasyRosterPlayer.player_id == player_id,
            )
        )

    session.current_overall_pick = 1
    session.status = "in_progress"
    session.current_pick_started_at = datetime.now(timezone.utc)
    session.paused_remaining_seconds = None
    database.commit()
    database.refresh(session)

    return build_draft_session_detail(
        database=database,
        session=session,
        user_id=user_id,
    )


def delete_draft_session(
    *,
    database: Session,
    draft_session_id: int,
    user_id: UUID | None = None,
) -> None:
    """Delete a draft session and its picks."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
    )
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None and not native_context.is_commissioner:
        raise HTTPException(
            status_code=403,
            detail="Commissioner access is required.",
        )

    if native_context is not None:
        delete_native_league_roster_rows(
            database=database,
            league_id=native_context.league.id,
        )
    else:
        delete_draft_generated_roster_rows(
            database=database,
            session=session,
        )
    database.execute(
        delete(DraftPick).where(
            DraftPick.draft_session_id == session.id,
        )
    )
    database.delete(session)
    if native_context is not None:
        native_context.league.status = "active"
        native_context.league.draft_status = "unscheduled"
        native_context.league.active_draft_session_id = None
        native_context.league.draft_scheduled_at = None
        native_context.league.draft_order_locked = False
        native_context.league.draft_room_note = None
    database.commit()


def delete_native_league_roster_rows(
    *,
    database: Session,
    league_id: int,
) -> None:
    """Clear roster rows for every team in one native league draft."""
    reset_league_season_data(database, league_id)
    team_ids = list(
        database.scalars(
            select(FantasyTeam.id).where(
                FantasyTeam.league_id == league_id,
            )
        ).all()
    )
    if not team_ids:
        return

    database.execute(
        delete(FantasyRosterPlayer).where(
            FantasyRosterPlayer.fantasy_team_id.in_(team_ids)
        )
    )


def complete_draft_session(
    *,
    database: Session,
    draft_session_id: int,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Mark a draft session complete."""
    session = require_draft_session(
        database=database,
        draft_session_id=draft_session_id,
    )
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None and not native_context.is_commissioner:
        raise HTTPException(
            status_code=403,
            detail="Commissioner access is required.",
        )
    session.status = "complete"
    if native_context is not None:
        native_context.league.draft_status = "complete"
        native_context.league.status = "active"
        native_context.league.active_draft_session_id = session.id
    database.commit()
    database.refresh(session)

    return build_draft_session_detail(
        database=database,
        session=session,
        user_id=user_id,
    )


def get_native_draft_user_context(
    *,
    database: Session,
    session: DraftSession,
    user_id: UUID | None,
) -> NativeDraftUserContext | None:
    """Return authenticated native-league context for a draft session."""
    if not isinstance(user_id, UUID):
        user_id = None
    if session.league_id is None:
        if session.owner_user_id is None and user_id is None:
            return None
        if user_id is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        if session.owner_user_id != user_id:
            raise HTTPException(
                status_code=403,
                detail="You do not have access to this draft session.",
            )
        return None

    league = database.get(
        FantasyLeague,
        session.league_id,
    )
    if not is_native_fantasy_iq_league(
        league,
    ):
        return None

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required for league drafts.",
        )

    try:
        membership = require_membership(
            database=database,
            league_id=league.id,
            user_id=user_id,
        )
    except MembershipNotFoundError as exc:
        raise HTTPException(
            status_code=403,
            detail="You do not have access to this league.",
        ) from exc

    team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league.id,
            FantasyTeam.user_id == user_id,
        )
    )
    if team is None:
        raise HTTPException(
            status_code=403,
            detail="You do not have a team in this league.",
        )

    return NativeDraftUserContext(
        league=league,
        team=team,
        is_commissioner=membership.role == "commissioner",
    )


def get_native_team_by_draft_position(
    *,
    database: Session,
    league_id: int,
    draft_position: int,
) -> FantasyTeam | None:
    """Return the native league team assigned to one draft position."""
    return database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.draft_position == draft_position,
        )
    )


def delete_draft_generated_roster_rows(
    *,
    database: Session,
    session: DraftSession,
) -> None:
    """Remove roster rows that were created by a draft session."""
    roster_rows = database.execute(
        select(
            DraftPick.fantasy_team_id,
            DraftPick.player_id,
        ).where(
            DraftPick.draft_session_id == session.id,
            DraftPick.fantasy_team_id.is_not(None),
        )
    ).all()

    for fantasy_team_id, player_id in roster_rows:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id == fantasy_team_id,
                FantasyRosterPlayer.player_id == player_id,
            )
        )


def require_non_native_draft_session(
    *,
    database: Session,
    session: DraftSession,
) -> None:
    """Prevent legacy Draft Assistant writes against native league drafts."""
    if session.league_id is None:
        return

    league = database.get(
        FantasyLeague,
        session.league_id,
    )
    if not is_native_fantasy_iq_league(
        league,
    ):
        return

    raise HTTPException(
        status_code=400,
        detail=(
            "Native league drafts use the authenticated multiplayer "
            "draft room."
        ),
    )


def is_native_fantasy_iq_league(
    league: FantasyLeague | None,
) -> bool:
    """Return whether a league belongs to native Fantasy IQ gameplay."""
    return bool(
        league is not None
        and league.provider == "fantasy_iq"
        and league.commissioner_user_id is not None
    )


def build_draft_session_detail(
    *,
    database: Session,
    session: DraftSession,
    include_analysis: bool = True,
    user_id: UUID | None = None,
) -> DraftSessionDetailResponse:
    """Build the complete live draft state."""
    native_context = get_native_draft_user_context(
        database=database,
        session=session,
        user_id=user_id,
    )
    if native_context is not None:
        locked_session = database.scalar(
            select(DraftSession)
            .where(DraftSession.id == session.id)
            .with_for_update()
        )
        if locked_session is not None:
            session = locked_session
        activate_scheduled_native_draft_if_ready(
            database=database,
            session=session,
            league=native_context.league,
        )
        advance_unassigned_native_draft_spots(
            database=database,
            session=session,
            league=native_context.league,
        )
        if process_expired_native_autopick(
            database=database,
            session=session,
            league=native_context.league,
        ):
            advance_unassigned_native_draft_spots(
                database=database,
                session=session,
                league=native_context.league,
            )
    active_team_id = (
        native_context.team.id
        if native_context is not None
        else session.fantasy_team_id
    )
    active_draft_position = (
        native_context.team.draft_position
        if native_context is not None
        else session.draft_position
    )
    picks = list_draft_picks(
        database=database,
        draft_session_id=session.id,
        season=session.season,
        scoring_format=session.scoring_format,
    )
    drafted_player_ids = [
        pick.player_id
        for pick in picks
    ]
    pick_state = calculate_pick_state(
        session,
        draft_position=active_draft_position,
    )
    pick_state = attach_pick_state_team_display(
        database=database,
        session=session,
        pick_state=pick_state,
    )

    board: DraftBoardResponse | None = None
    recommendation: DraftRecommendationResponse | None = None

    if include_analysis and not pick_state.is_complete:
        board = build_draft_board_response(
            database=database,
            season=session.season,
            scoring_format=session.scoring_format,
            drafted_player_ids=drafted_player_ids,
            team_id=active_team_id,
            league_id=session.league_id,
            draft_round=pick_state.current_round,
            round_count=session.round_count,
            limit=250,
        )

        if board.players:
            roster_context = load_roster_context(
                database=database,
                team_id=active_team_id,
                league_id=session.league_id,
                league_config=(
                    get_session_league_config(
                        database=database,
                        session=session,
                    )
                    if session.league_id is None
                    else None
                ),
                season=session.season,
                scoring_format=session.scoring_format,
            )
            recommendation = build_draft_recommendation_response(
                board=board,
                roster_context=roster_context,
                draft_round=pick_state.current_round,
                pick=pick_state.overall_pick,
            )

    return DraftSessionDetailResponse(
        session=DraftSessionSummary.model_validate(session),
        pick_state=pick_state,
        picks=picks,
        drafted_player_ids=drafted_player_ids,
        recommendation=recommendation,
        board=board,
        user_roster=build_user_roster_summary(
            database=database,
            session=session,
            fantasy_team_id=active_team_id,
        ),
        league_team_grades=(
            build_league_team_grades(
                database=database,
                session=session,
            )
            if include_analysis and pick_state.is_complete
            else []
        ),
    )


def build_league_team_grades(
    *,
    database: Session,
    session: DraftSession,
) -> list[DraftLeagueTeamGrade]:
    """Return draft grades for every team in a native league."""
    if session.league_id is None:
        return []

    league = database.get(
        FantasyLeague,
        session.league_id,
    )
    if not is_native_fantasy_iq_league(league):
        return []

    rows = database.execute(
        select(FantasyTeam, User)
        .outerjoin(User, User.id == FantasyTeam.user_id)
        .where(FantasyTeam.league_id == session.league_id)
        .order_by(
            FantasyTeam.draft_position.asc().nulls_last(),
            FantasyTeam.name.asc(),
        )
    ).all()

    grades: list[DraftLeagueTeamGrade] = []
    for fantasy_team, user in rows:
        summary = build_user_roster_summary(
            database=database,
            session=session,
            fantasy_team_id=fantasy_team.id,
        )
        grades.append(
            DraftLeagueTeamGrade(
                fantasy_team_id=fantasy_team.id,
                team_name=fantasy_team.name,
                manager_name=(
                    user.display_name
                    if user is not None
                    else fantasy_team.owner_name
                ),
                draft_position=fantasy_team.draft_position,
                drafted_player_count=summary.drafted_player_count,
                starter_slots_filled=summary.starter_slots_filled,
                starter_count=summary.starter_count,
                bench_slots_filled=summary.bench_slots_filled,
                bench_count=summary.bench_count,
                total_estimated_ppr=summary.total_estimated_ppr,
                draft_score=summary.draft_score,
                draft_grade=summary.draft_grade,
            )
        )

    return grades


def attach_pick_state_team_display(
    *,
    database: Session,
    session: DraftSession,
    pick_state: DraftPickState,
) -> DraftPickState:
    """Attach native league team labels for the team on the clock."""
    if (
        session.league_id is None
        or pick_state.team_currently_selecting is None
    ):
        return pick_state

    row = database.execute(
        select(FantasyTeam, User)
        .outerjoin(
            User,
            User.id == FantasyTeam.user_id,
        )
        .where(
            FantasyTeam.league_id == session.league_id,
            FantasyTeam.draft_position
            == pick_state.team_currently_selecting,
        )
    ).first()

    if row is None:
        return pick_state

    team, user = row
    manager_name = (
        user.display_name
        if user is not None
        else team.owner_name
    )

    return pick_state.model_copy(
        update={
            "team_currently_selecting_name": team.name,
            "manager_currently_selecting_name": manager_name,
        }
    )


def calculate_pick_state(
    session: DraftSession,
    *,
    draft_position: int | None = None,
) -> DraftPickState:
    """Calculate current round, pick, and next user turn."""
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
        return DraftPickState(
            current_round=session.round_count,
            overall_pick=current_overall_pick,
            pick_in_round=session.team_count,
            team_currently_selecting=None,
            user_next_pick=None,
            selections_until_user_turn=None,
            is_user_turn=False,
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
    team_currently_selecting = drafting_team_position(
        team_count=session.team_count,
        draft_type=session.draft_type,
        round_number=current_round,
        pick_in_round=pick_in_round,
    )
    active_draft_position = (
        draft_position
        if draft_position is not None
        else (session.draft_position if session.league_id is None else None)
    )
    next_user_pick = find_next_user_pick(
        session,
        draft_position=active_draft_position,
    )

    return DraftPickState(
        current_round=current_round,
        overall_pick=current_overall_pick,
        pick_in_round=pick_in_round,
        team_currently_selecting=team_currently_selecting,
        user_next_pick=next_user_pick,
        selections_until_user_turn=(
            next_user_pick - current_overall_pick
            if next_user_pick is not None
            else None
        ),
        is_user_turn=(
            team_currently_selecting
            == active_draft_position
        ),
        is_complete=False,
    )


def find_next_user_pick(
    session: DraftSession,
    *,
    draft_position: int | None = None,
) -> int | None:
    """Return the next overall pick owned by the user."""
    active_draft_position = draft_position or session.draft_position
    for overall_pick in range(
        session.current_overall_pick,
        total_draft_picks(session) + 1,
    ):
        round_number = (
            (overall_pick - 1)
            // session.team_count
        ) + 1
        pick_in_round = (
            (overall_pick - 1)
            % session.team_count
        ) + 1
        if (
            drafting_team_position(
                team_count=session.team_count,
                draft_type=session.draft_type,
                round_number=round_number,
                pick_in_round=pick_in_round,
            )
            == active_draft_position
        ):
            return overall_pick

    return None


def drafting_team_position(
    *,
    team_count: int,
    draft_type: str,
    round_number: int,
    pick_in_round: int,
) -> int:
    """Return the team draft slot currently selecting."""
    if draft_type == "snake" and round_number % 2 == 0:
        return team_count - pick_in_round + 1

    return pick_in_round


def total_draft_picks(
    session: DraftSession,
) -> int:
    """Return total picks in a draft."""
    return session.team_count * session.round_count


def list_draft_picks(
    *,
    database: Session,
    draft_session_id: int,
    season: int,
    scoring_format: str,
) -> list[DraftPickResponse]:
    """Return draft picks with player display and estimated points."""
    statement = (
        select(DraftPick, Player, FantasyTeam, User)
        .join(Player, Player.gsis_id == DraftPick.player_id)
        .outerjoin(
            FantasyTeam,
            FantasyTeam.id == DraftPick.fantasy_team_id,
        )
        .outerjoin(User, User.id == FantasyTeam.user_id)
        .where(DraftPick.draft_session_id == draft_session_id)
        .order_by(DraftPick.overall_pick.asc())
    )
    ppr_lookup = fetch_estimated_ppr_lookup(
        database=database,
        season=season,
        scoring_format=scoring_format,
    )

    return [
        DraftPickResponse(
            id=pick.id,
            draft_session_id=pick.draft_session_id,
            overall_pick=pick.overall_pick,
            round=pick.round,
            pick_in_round=pick.pick_in_round,
            drafting_team_position=pick.drafting_team_position,
            fantasy_team_id=pick.fantasy_team_id,
            fantasy_team_name=(
                fantasy_team.name
                if fantasy_team is not None
                else None
            ),
            fantasy_team_manager_name=(
                user.display_name
                if user is not None
                else (
                    fantasy_team.owner_name
                    if fantasy_team is not None
                    else None
                )
            ),
            player_id=pick.player_id,
            is_user_pick=pick.is_user_pick,
            created_at=pick.created_at,
            display_name=player.display_name,
            headshot=player.headshot,
            position=normalize_position(player.position),
            team=player.latest_team,
            estimated_ppr=ppr_lookup.get(pick.player_id, 0.0),
        )
        for pick, player, fantasy_team, user in database.execute(
            statement
        ).all()
    ]


def build_user_roster_summary(
    *,
    database: Session,
    session: DraftSession,
    fantasy_team_id: int | None = None,
) -> DraftRosterSummary:
    """Build the user's drafted team panel data."""
    active_fantasy_team_id = (
        fantasy_team_id
        if fantasy_team_id is not None
        else session.fantasy_team_id
    )
    user_picks = list_draft_picks(
        database=database,
        draft_session_id=session.id,
        season=session.season,
        scoring_format=session.scoring_format,
    )
    native_roster_context = is_native_fantasy_iq_league(
        database.get(FantasyLeague, session.league_id)
        if session.league_id is not None
        else None
    )
    if native_roster_context:
        user_picks = [
            pick
            for pick in user_picks
            if pick.fantasy_team_id == active_fantasy_team_id
        ]
    else:
        user_picks = [
            pick
            for pick in user_picks
            if pick.is_user_pick
        ]
    roster_slots = fetch_synced_roster_slots(
        database=database,
        fantasy_team_id=active_fantasy_team_id,
    )
    lookup_player_ids = {
        pick.player_id
        for pick in user_picks
    }
    lookup_player_ids.update(
        player_id
        for player_id in roster_slots.values()
        if player_id
    )
    players_by_id = fetch_board_player_lookup(
        database=database,
        session=session,
        fantasy_team_id=active_fantasy_team_id,
        player_ids=list(lookup_player_ids),
    )
    configured_starter_slots = get_session_starter_slots(
        database=database,
        session=session,
    )
    configured_bench_slots = get_session_bench_slots(
        database=database,
        session=session,
    )
    configured_roster_slots = (
        *configured_starter_slots,
        *configured_bench_slots,
    )

    slots: list[DraftRosterSlot] = []
    used_player_ids: set[str] = set()

    for slot in configured_roster_slots:
        player_id = roster_slots.get(slot)
        board_player = (
            players_by_id.get(player_id)
            if player_id
            else None
        )

        if board_player is not None:
            used_player_ids.add(board_player.player_id)

        slots.append(
            DraftRosterSlot(
                roster_slot=slot,
                is_starter=is_session_starter_slot(
                    slot,
                    configured_starter_slots,
                ),
                player=board_player,
            )
        )

    for pick in user_picks:
        if pick.player_id in used_player_ids:
            continue

        board_player = players_by_id.get(
            pick.player_id
        ) or build_roster_player_from_pick(pick)
        if board_player is None:
            continue

        assigned_to_open_slot = False
        preferred_slots = (
            *preferred_starter_slots(
                board_player.position,
                configured_starter_slots,
            ),
            *configured_bench_slots,
        )

        for preferred_slot in preferred_slots:
            roster_slot = next(
                (
                    slot
                    for slot in slots
                    if slot.roster_slot == preferred_slot
                    and slot.player is None
                ),
                None,
            )

            if roster_slot is None:
                continue

            roster_slot.player = board_player
            used_player_ids.add(board_player.player_id)
            assigned_to_open_slot = True
            break

        if not assigned_to_open_slot:
            slots.append(
                DraftRosterSlot(
                    roster_slot=f"DRAFTED-{pick.overall_pick}",
                    is_starter=False,
                    player=board_player,
                )
            )

    position_totals: dict[str, float] = {
        position: 0.0
        for position in SUPPORTED_DRAFT_POSITIONS
    }
    roster_counts: dict[str, int] = {
        position: 0
        for position in SUPPORTED_DRAFT_POSITIONS
    }
    starter_counts: dict[str, int] = {
        position: 0
        for position in SUPPORTED_DRAFT_POSITIONS
    }
    starter_slots_filled = 0
    bench_slots_filled = 0

    for slot in slots:
        if slot.player is None:
            continue

        if slot.is_starter:
            starter_slots_filled += 1
            if slot.player.position in starter_counts:
                starter_counts[slot.player.position] += 1
        else:
            bench_slots_filled += 1

        if slot.player.position in position_totals:
            roster_counts[slot.player.position] += 1
            position_totals[slot.player.position] += (
                slot.player.fantasy_points_per_game
            )

    strongest_position = max(
        position_totals,
        key=position_totals.get,
    )
    weakest_position = min(
        position_totals,
        key=position_totals.get,
    )
    roster_draft_scores = [
        slot.player.draft_score
        for slot in slots
        if slot.player is not None
    ]
    draft_score = (
        round(
            sum(roster_draft_scores)
            / len(roster_draft_scores),
            2,
        )
        if roster_draft_scores
        else 0.0
    )

    session_config = get_session_league_config(
        database=database,
        session=session,
    )
    position_needs = calculate_position_needs(
        roster_counts,
        starter_counts,
        open_starter_slots=tuple(
            slot.roster_slot
            for slot in slots
            if slot.is_starter and slot.player is None
        ),
        starter_requirements=build_starter_requirements(
            session_config,
        ),
    )

    return DraftRosterSummary(
        slots=slots,
        total_estimated_ppr=round(
            sum(position_totals.values()),
            2,
        ),
        draft_score=draft_score,
        draft_grade=grade_draft_score(
            draft_score,
        ),
        drafted_player_count=len(roster_draft_scores),
        starter_count=len(configured_starter_slots),
        bench_count=len(configured_bench_slots),
        starter_slots_filled=starter_slots_filled,
        bench_slots_filled=bench_slots_filled,
        strongest_position=(
            strongest_position
            if position_totals[strongest_position] > 0
            else None
        ),
        weakest_position=weakest_position,
        position_needs=position_needs,
    )


def grade_draft_score(
    score: float,
) -> str:
    """Return a simple draft-quality grade for the tracked roster."""
    if score >= 140:
        return "A+"
    if score >= 125:
        return "A"
    if score >= 110:
        return "B"
    if score >= 95:
        return "C"
    if score >= 80:
        return "D"
    if score > 0:
        return "F"
    return "-"


def build_roster_player_from_pick(
    pick: DraftPickResponse,
) -> DraftBoardPlayer | None:
    """Build a roster-display player when a pick is outside the board lookup."""
    if pick.position is None:
        return None

    return DraftBoardPlayer(
        rank=max(
            int(pick.overall_pick),
            1,
        ),
        player_id=pick.player_id,
        display_name=pick.display_name,
        headshot=pick.headshot,
        position=pick.position,
        team=pick.team,
        bye_week=None,
        games_played=0,
        fantasy_points_per_game=pick.estimated_ppr,
        replacement_level=0.0,
        value_over_replacement=pick.estimated_ppr,
        reliability_multiplier=1.0,
        workload_bonus=0.0,
        elite_player_premium=0.0,
        base_draft_value=pick.estimated_ppr,
        roster_need_bonus=0.0,
        positional_scarcity_bonus=0.0,
        positional_overload_penalty=0.0,
        round_strategy_adjustment=0.0,
        draft_score=pick.estimated_ppr,
        projected_ppg=None,
        projection_available=False,
        projection_source=None,
        historical_ppg=pick.estimated_ppr,
        previous_season_ppg=None,
        value_source="recorded_pick",
        overall_rank=None,
        tier=None,
        position_rank=pick.position,
        adp=None,
        adp_difference=None,
        explanation="Recorded draft pick.",
    )


def fetch_board_player_lookup(
    *,
    database: Session,
    session: DraftSession,
    fantasy_team_id: int | None = None,
    player_ids: list[str],
) -> dict[str, object]:
    """Return DraftBoardPlayer values for already drafted user players."""
    if not player_ids:
        return {}

    active_fantasy_team_id = fantasy_team_id or session.fantasy_team_id
    replacement_levels = build_draft_board_response(
        database=database,
        season=session.season,
        scoring_format=session.scoring_format,
        drafted_player_ids=[],
        team_id=active_fantasy_team_id,
        league_id=session.league_id,
        draft_round=1,
        round_count=session.round_count,
        limit=250,
    ).replacement_levels

    from services.draft_assistant import fetch_draft_candidates

    analytics_service = AnalyticsService(
        database,
    )

    candidates = fetch_draft_candidates(
        database=database,
        analytics_service=analytics_service,
        season=session.season,
        scoring_format=session.scoring_format,
        replacement_levels=replacement_levels,
        drafted_player_ids=set(),
    )
    candidate_lookup = {
        candidate.player_id: candidate
        for candidate in candidates
        if candidate.player_id in player_ids
    }
    roster_context = load_roster_context(
        database=database,
        team_id=active_fantasy_team_id,
        league_id=session.league_id,
        season=session.season,
        scoring_format=session.scoring_format,
    )
    need_lookup = {
        need.position: need.need_score
        for need in roster_context.position_needs
    }

    return {
        player_id: build_draft_board_player(
            candidate=candidate,
            roster_counts=roster_context.roster_counts,
            position_needs=roster_context.position_needs,
            need_lookup=need_lookup,
            scarcity_bonus=0.0,
            draft_round=1,
            round_count=session.round_count,
            open_starter_slot_names=(
                roster_context
                .open_starter_slot_names
            ),
        )
        for player_id, candidate in candidate_lookup.items()
    }


def fetch_synced_roster_slots(
    *,
    database: Session,
    fantasy_team_id: int | None,
) -> dict[str, str]:
    """Return roster slot to player id for the synced fantasy team."""
    if fantasy_team_id is None:
        return {}

    return {
        roster_player.roster_slot: roster_player.player_id
        for roster_player in database.scalars(
            select(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id
                == fantasy_team_id,
            )
        ).all()
    }


def fetch_estimated_ppr_lookup(
    *,
    database: Session,
    season: int,
    scoring_format: str,
) -> dict[str, float]:
    """Return selected historical-season fantasy points per game."""
    if is_2026_ppr_projection_context(
        season=season,
        scoring_format=scoring_format,
    ):
        projection_lookup = (
            fetch_player_projection_map(
                database=database,
                season=season,
                scoring_format=scoring_format,
                require_projected_ppg=True,
            )
        )
        projected_ppg_lookup = {
            player_id: round(
                float(
                    projection.projected_ppg
                    or 0.0
                ),
                2,
            )
            for player_id, projection
            in projection_lookup.items()
            if projection.projection_available
        }
        historical_lookup = fetch_estimated_ppr_lookup(
            database=database,
            season=2025,
            scoring_format=scoring_format,
        )
        return {
            **historical_lookup,
            **projected_ppg_lookup,
        }

    points_column = scoring_column(scoring_format)
    statement = (
        select(
            WeeklyFantasyStat.player_id,
            count_games().label("games_played"),
            sum_column(points_column).label("total_points"),
        )
        .where(
            *season_filters(
                season=season,
                season_type="REG",
            )
        )
        .group_by(WeeklyFantasyStat.player_id)
    )

    return {
        row.player_id: round(
            float(row.total_points or 0)
            / int(row.games_played or 1),
            2,
        )
        for row in database.execute(statement).all()
        if int(row.games_played or 0) > 0
    }


def player_already_drafted(
    *,
    database: Session,
    draft_session_id: int,
    player_id: str,
) -> bool:
    """Return whether a player has already been picked."""
    return (
        database.scalar(
            select(func.count()).select_from(DraftPick).where(
                DraftPick.draft_session_id == draft_session_id,
                DraftPick.player_id == player_id,
            )
        )
        or 0
    ) > 0


def latest_pick(
    *,
    database: Session,
    draft_session_id: int,
) -> DraftPick | None:
    """Return the latest recorded pick."""
    return database.scalar(
        select(DraftPick)
        .where(DraftPick.draft_session_id == draft_session_id)
        .order_by(DraftPick.overall_pick.desc())
    )


def find_best_open_roster_slot(
    *,
    database: Session,
    session: DraftSession,
    player: Player,
    fantasy_team_id: int | None = None,
) -> str | None:
    """Return the best valid open slot for a drafted user player."""
    fantasy_team_id = fantasy_team_id or session.fantasy_team_id

    if fantasy_team_id is None:
        return None

    normalized_position = normalize_position(
        player.position,
    )

    if (
        normalized_position
        in SINGLE_ROSTER_SPECIALIST_POSITIONS
        and fantasy_team_has_position(
            database=database,
            fantasy_team_id=fantasy_team_id,
            position=normalized_position,
        )
    ):
        return None

    configured_starter_slots = get_session_starter_slots(
        database=database,
        session=session,
    )

    occupied_slots = set(
        database.scalars(
            select(FantasyRosterPlayer.roster_slot).where(
                FantasyRosterPlayer.fantasy_team_id
                == fantasy_team_id,
            )
        ).all()
    )

    for slot in preferred_starter_slots(
        player.position,
        configured_starter_slots,
    ):
        if slot not in occupied_slots:
            return slot

    for slot in get_session_bench_slots(
        database=database,
        session=session,
    ):
        if slot not in occupied_slots:
            return slot

    return None


def fantasy_team_has_position(
    *,
    database: Session,
    fantasy_team_id: int,
    position: str,
) -> bool:
    """Return whether a fantasy team already has a position rostered."""
    normalized_position = normalize_position(
        position,
    )
    statement = (
        select(FantasyRosterPlayer.player_id)
        .where(
            FantasyRosterPlayer.fantasy_team_id
            == fantasy_team_id,
        )
    )

    for player_id in database.scalars(statement).all():
        player = database.get(Player, player_id)
        if (
            player is not None
            and normalize_position(player.position)
            == normalized_position
        ):
            return True

    return False


def draft_team_has_position(
    *,
    database: Session,
    draft_session_id: int,
    drafting_team_position: int,
    position: str,
) -> bool:
    """Return whether a draft slot already selected a position."""
    normalized_position = normalize_position(
        position,
    )
    statement = (
        select(DraftPick.player_id)
        .where(
            DraftPick.draft_session_id
            == draft_session_id,
            DraftPick.drafting_team_position
            == drafting_team_position,
        )
    )

    for player_id in database.scalars(statement).all():
        player = database.get(Player, player_id)
        if (
            player is not None
            and normalize_position(player.position)
            == normalized_position
        ):
            return True

    return False


def preferred_starter_slots(
    position: str | None,
    starter_slots: tuple[str, ...] = STARTER_SLOTS,
) -> list[str]:
    """Return preferred starter slots for a position."""
    normalized_position = normalize_position(position)

    if normalized_position == "QB":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("QB-")
            or slot.startswith("SUPERFLEX-")
        ]

    if normalized_position == "RB":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("RB-")
            or slot.startswith("FLEX-")
            or slot.startswith("SUPERFLEX-")
        ]

    if normalized_position == "WR":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("WR-")
            or slot.startswith("FLEX-")
            or slot.startswith("SUPERFLEX-")
        ]

    if normalized_position == "TE":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("TE-")
            or slot.startswith("FLEX-")
            or slot.startswith("SUPERFLEX-")
        ]

    if normalized_position == "DST":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("DST-")
        ]

    if normalized_position == "K":
        return [
            slot
            for slot in starter_slots
            if slot.startswith("K-")
        ]

    return []


def get_session_starter_slots(
    *,
    database: Session,
    session: DraftSession,
) -> tuple[str, ...]:
    """Return the session's configured starter slots."""
    league_config = get_session_league_config(
        database=database,
        session=session,
    )

    if league_config is None:
        return STARTER_SLOTS

    return tuple(
        build_starter_slots(
            league_config,
        )
    )


def get_session_bench_slots(
    *,
    database: Session,
    session: DraftSession,
) -> tuple[str, ...]:
    """Return the session's configured bench slots."""
    league_config = get_session_league_config(
        database=database,
        session=session,
    )

    if league_config is None:
        return BENCH_SLOTS

    return tuple(
        build_bench_slots(
            league_config,
        )
    )


def get_session_league_config(
    *,
    database: Session,
    session: DraftSession,
):
    """Return analytics league config for a session, with legacy fallback."""
    if session.league_id is None:
        return LeagueAnalyticsConfig(
            league_id=0,
            season=session.season,
            team_count=max(
                int(session.team_count),
                2,
            ),
            scoring_format=session.scoring_format,
            qb_slots=max(
                int(session.qb_slots),
                0,
            ),
            rb_slots=max(
                int(session.rb_slots),
                0,
            ),
            wr_slots=max(
                int(session.wr_slots),
                0,
            ),
            te_slots=max(
                int(session.te_slots),
                0,
            ),
            flex_slots=max(
                int(session.flex_slots),
                0,
            ),
            superflex_slots=max(
                int(session.superflex_slots),
                0,
            ),
            dst_slots=max(
                int(session.dst_slots),
                0,
            ),
            k_slots=1,
            bench_slots=max(
                int(session.bench_slots),
                0,
            ),
            ir_slots=max(
                int(session.ir_slots),
                0,
            ),
            draft_type=session.draft_type,
            draft_rounds=max(
                int(session.round_count),
                1,
            ),
        )

    try:
        return get_league_analytics_config(
            database=database,
            league_id=session.league_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail="Fantasy league not found.",
        ) from exc


def is_session_starter_slot(
    roster_slot: str,
    starter_slots: tuple[str, ...],
) -> bool:
    """Return whether a roster slot is a configured starter slot."""
    return roster_slot in starter_slots


def is_starter_slot(
    roster_slot: str,
) -> bool:
    """Return whether a roster slot is a starter slot."""
    return roster_slot in STARTER_SLOTS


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
