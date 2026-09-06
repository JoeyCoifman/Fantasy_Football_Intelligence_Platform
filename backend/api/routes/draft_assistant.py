"""FastAPI routes for the Fantasy IQ Draft Assistant."""

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth import bearer_scheme, get_authenticated_user_id, verify_access_token
from app.database import get_db
from schemas.draft_assistant import (
    DraftBoardResponse,
    DraftPickCreate,
    DraftRecommendationRequest,
    DraftRecommendationResponse,
    DraftSessionCreate,
    DraftSessionDetailResponse,
    DraftSessionListResponse,
    ScoringFormat,
    SupportedDraftPosition,
)
from services.draft_assistant import (
    build_draft_board_response,
    build_draft_recommendation_response,
    load_roster_context,
    resolve_draft_league_id,
)
from services.draft_session import (
    complete_draft_session,
    create_draft_session,
    delete_draft_session,
    get_draft_session_detail,
    list_resumable_draft_sessions,
    record_draft_pick,
    reset_draft_session,
    undo_latest_draft_pick,
)
from services.ai_advisor import AIAdvisorService
from services.ai_advisor.decision import (
    resolve_draft_override_player_id,
)


router = APIRouter(
    prefix="/draft",
    tags=["Draft Assistant"],
)
logger = logging.getLogger(__name__)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]
OptionalCredentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(bearer_scheme),
]


def get_optional_user_id(
    credentials: OptionalCredentials,
) -> UUID | None:
    """Return the authenticated user ID for persisted draft operations."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Bearer authentication required.",
        )

    claims = verify_access_token(credentials.credentials)
    return UUID(str(claims["sub"]))


@router.post(
    "/sessions",
    response_model=DraftSessionDetailResponse,
)
def create_session(
    payload: DraftSessionCreate,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Create a persisted live draft session."""
    return create_draft_session(
        database=database,
        payload=payload,
        user_id=user_id,
    )


@router.get(
    "/sessions",
    response_model=DraftSessionListResponse,
)
def list_sessions(
    database: DatabaseSession,
    user_id: UUID = Depends(get_authenticated_user_id),
) -> DraftSessionListResponse:
    """Return resumable live draft sessions."""
    return list_resumable_draft_sessions(
        database=database,
        user_id=user_id,
    )


@router.get(
    "/sessions/{draft_session_id}",
    response_model=DraftSessionDetailResponse,
)
def get_session(
    draft_session_id: int,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Load one draft session."""
    return get_draft_session_detail(
        database=database,
        draft_session_id=draft_session_id,
        user_id=user_id,
    )


@router.post(
    "/sessions/{draft_session_id}/picks",
    response_model=DraftSessionDetailResponse,
)
def record_pick(
    draft_session_id: int,
    payload: DraftPickCreate,
    database: DatabaseSession,
    include_analysis: bool = Query(
        True,
        description="Include draft board and recommendation analysis.",
    ),
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Record the current draft pick."""
    return record_draft_pick(
        database=database,
        draft_session_id=draft_session_id,
        payload=payload,
        include_analysis=include_analysis,
        user_id=user_id,
    )


@router.delete(
    "/sessions/{draft_session_id}/picks/latest",
    response_model=DraftSessionDetailResponse,
)
def undo_latest_pick(
    draft_session_id: int,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Undo the latest recorded draft pick."""
    return undo_latest_draft_pick(
        database=database,
        draft_session_id=draft_session_id,
        user_id=user_id,
    )


@router.post(
    "/sessions/{draft_session_id}/reset",
    response_model=DraftSessionDetailResponse,
)
def reset_session(
    draft_session_id: int,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Reset a draft session to pick one."""
    return reset_draft_session(
        database=database,
        draft_session_id=draft_session_id,
        user_id=user_id,
    )


@router.post(
    "/sessions/{draft_session_id}/complete",
    response_model=DraftSessionDetailResponse,
)
def complete_session(
    draft_session_id: int,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> DraftSessionDetailResponse:
    """Mark a draft session complete."""
    return complete_draft_session(
        database=database,
        draft_session_id=draft_session_id,
        user_id=user_id,
    )


@router.delete(
    "/sessions/{draft_session_id}",
    status_code=204,
)
def delete_session(
    draft_session_id: int,
    database: DatabaseSession,
    user_id: UUID | None = Depends(get_optional_user_id),
) -> Response:
    """Delete a draft session."""
    delete_draft_session(
        database=database,
        draft_session_id=draft_session_id,
        user_id=user_id,
    )
    return Response(status_code=204)


@router.get(
    "/board",
    response_model=DraftBoardResponse,
)
def get_draft_board(
    database: DatabaseSession,
    season: int = Query(default=2026, ge=1999, le=2100),
    scoring_format: ScoringFormat = Query(default="ppr"),
    position: SupportedDraftPosition | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    drafted_player_ids: list[str] | None = Query(default=None),
    team_id: int | None = Query(default=None, ge=1),
    round: int = Query(default=1, ge=1, le=30),
    round_count: Annotated[int, Query(ge=1, le=30)] = 16,
    _user_id: UUID = Depends(get_authenticated_user_id),
) -> DraftBoardResponse:
    """Return a ranked draft board for the current draft state."""
    board = build_draft_board_response(
        database=database,
        season=season,
        scoring_format=scoring_format,
        drafted_player_ids=drafted_player_ids,
        team_id=team_id,
        draft_round=round,
        round_count=round_count,
        position=position,
        limit=limit,
    )

    validate_draft_board(
        board=board,
        season=season,
        has_filters=bool(
            position
            or drafted_player_ids
        ),
    )

    return board


@router.post(
    "/recommend",
    response_model=DraftRecommendationResponse,
)
def recommend_draft_pick(
    payload: DraftRecommendationRequest,
    database: DatabaseSession,
    _user_id: UUID = Depends(get_authenticated_user_id),
) -> DraftRecommendationResponse:
    """Recommend the next draft pick for the current draft state."""
    board = build_draft_board_response(
        database=database,
        season=payload.season,
        scoring_format=payload.scoring_format,
        drafted_player_ids=payload.drafted_player_ids,
        team_id=payload.team_id,
        league_id=payload.league_id,
        draft_round=payload.round,
        round_count=payload.round_count,
        limit=250,
    )

    validate_draft_board(
        board=board,
        season=payload.season,
        has_filters=bool(
            payload.drafted_player_ids
        ),
    )

    roster_context = load_roster_context(
        database=database,
        team_id=payload.team_id,
        league_id=payload.league_id,
        season=payload.season,
        scoring_format=payload.scoring_format,
    )

    recommendation = build_draft_recommendation_response(
        board=board,
        roster_context=roster_context,
        draft_round=payload.round,
        pick=payload.pick,
    )

    if payload.include_ai and not payload.is_user_turn:
        recommendation.ai_analysis = None
        recommendation.ai_status = "not_user_turn"
    elif payload.include_ai:
        ai_analysis, ai_status = build_safe_draft_ai_analysis(
            database=database,
            payload=payload,
            recommendation=recommendation,
        )
        recommendation.ai_analysis = ai_analysis
        recommendation.ai_status = ai_status
        apply_draft_ai_final_decision(
            recommendation=recommendation,
            ai_analysis=ai_analysis,
        )

    return recommendation


def apply_draft_ai_final_decision(
    *,
    recommendation: DraftRecommendationResponse,
    ai_analysis,
) -> None:
    """Promote a valid AI draft disagreement to final recommendation."""
    candidates = [
        recommendation.recommended_player,
        *recommendation.alternatives,
        *recommendation.best_available,
    ]
    candidates_by_id = {
        player.player_id: player
        for player in candidates
    }
    selected_player_id = resolve_draft_override_player_id(
        analysis=ai_analysis,
        candidate_player_ids=list(candidates_by_id),
    )

    if selected_player_id is None:
        recommendation.final_recommended_player = (
            recommendation.recommended_player
        )
        recommendation.recommendation_source = "algorithm"
        recommendation.ai_override_reason = None
        return

    recommendation.final_recommended_player = (
        candidates_by_id[selected_player_id]
    )
    recommendation.recommendation_source = "ai_override"
    recommendation.ai_override_reason = (
        ai_analysis.result.summary
        if ai_analysis is not None
        else None
    )


def build_safe_draft_ai_analysis(
    *,
    database: Session,
    payload: DraftRecommendationRequest,
    recommendation: DraftRecommendationResponse,
):
    """Attach optional AI reasoning without affecting deterministic output."""
    try:
        league_id = resolve_draft_league_id(
            database=database,
            team_id=payload.team_id,
            league_id=payload.league_id,
        )

        if league_id is None:
            return None, "league_context_unavailable"

        candidate_player_ids = [
            recommendation.recommended_player.player_id,
            *[
                player.player_id
                for player in recommendation.alternatives[:4]
            ],
        ]

        if not candidate_player_ids:
            return None, "no_candidate_context"

        compact_algorithm_recommendation = (
            build_compact_draft_algorithm_payload(
                recommendation,
            )
        )

        service = AIAdvisorService(database)
        return (
            service.draft_analysis(
                candidate_player_ids=candidate_player_ids,
                season=payload.season,
                week=payload.week or 1,
                scoring_format=payload.scoring_format,
                league_id=league_id,
                algorithm_recommendation=(
                    compact_algorithm_recommendation
                ),
                team_context=(
                    recommendation.team_context.model_dump()
                ),
            ),
            "available",
        )

    except Exception as exc:  # pragma: no cover - fallback path is environment-dependent.
        logger.warning(
            "Draft AI analysis unavailable: %s",
            exc,
        )
        return None, "unavailable"


def build_compact_draft_algorithm_payload(
    recommendation: DraftRecommendationResponse,
) -> dict[str, Any]:
    """Keep draft AI evidence small and deterministic."""
    return {
        "recommended_player": build_compact_draft_player(
            recommendation.recommended_player,
        ),
        "alternatives": [
            build_compact_draft_player(player)
            for player in recommendation.alternatives[:4]
        ],
        "recommendation_type": (
            recommendation.recommendation_type.model_dump()
        ),
        "score_breakdown": (
            recommendation.score_breakdown.model_dump()
        ),
        "reason_points": recommendation.reason_points,
        "next_best_comparison": (
            recommendation.next_best_comparison.model_dump()
        ),
    }


def build_compact_draft_player(player) -> dict[str, Any]:
    """Return only AI-relevant draft candidate fields."""
    return {
        "player_id": player.player_id,
        "display_name": player.display_name,
        "position": player.position,
        "team": player.team,
        "bye_week": player.bye_week,
        "fantasy_points_per_game": (
            player.fantasy_points_per_game
        ),
        "projection": {
            "projected_ppg": player.projected_ppg,
            "available": player.projection_available,
            "source": player.projection_source,
            "overall_rank": player.overall_rank,
            "position_rank": player.position_rank,
            "tier": player.tier,
            "adp": player.adp,
            "adp_difference": player.adp_difference,
            "value_source": player.value_source,
        },
        "historical": {
            "historical_ppg": player.historical_ppg,
            "previous_season_ppg": (
                player.previous_season_ppg
            ),
        },
        "value_over_replacement": (
            player.value_over_replacement
        ),
        "base_draft_value": player.base_draft_value,
        "roster_need_bonus": player.roster_need_bonus,
        "positional_scarcity_bonus": (
            player.positional_scarcity_bonus
        ),
        "positional_overload_penalty": (
            player.positional_overload_penalty
        ),
        "round_strategy_adjustment": (
            player.round_strategy_adjustment
        ),
        "draft_score": player.draft_score,
    }


def validate_draft_board(
    *,
    board: DraftBoardResponse,
    season: int,
    has_filters: bool,
) -> None:
    """Raise clear 400 errors for unavailable draft boards."""
    if board.players:
        return

    if not any(
        value > 0
        for value in board.replacement_levels.values()
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Draft Assistant is unavailable for {season} because "
                "usable season statistics do not exist."
            ),
        )

    if has_filters:
        raise HTTPException(
            status_code=400,
            detail=(
                "No eligible players remain after applying drafted-player "
                "and position filters."
            ),
        )

    raise HTTPException(
        status_code=400,
        detail="No eligible draftable players are available.",
    )
