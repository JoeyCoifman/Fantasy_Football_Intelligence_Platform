"""API routes for the Fantasy IQ Draft Simulator."""

from __future__ import annotations

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from models.user import User
from schemas.draft_simulator import (
    DraftSimulationAdvanceRequest,
    DraftSimulationAdvanceResponse,
    DraftSimulationCreate,
    DraftSimulationCreateResponse,
    DraftSimulationRecommendationResponse,
    DraftSimulationStateResponse,
    DraftSimulationSummary,
    DraftSimulationUserPickRequest,
    DraftSimulationUserPickResponse,
)
from services.draft_simulator import (
    DraftSimulationService,
)


router = APIRouter(
    prefix="/draft-simulator",
    tags=["Draft Simulator"],
)


def get_simulation_service(
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DraftSimulationService:
    """Build a simulator service scoped to the authenticated owner."""
    return DraftSimulationService(database, user_id=current_user.id)


SimulationService = Annotated[
    DraftSimulationService,
    Depends(get_simulation_service),
]


# ============================================================================
# CREATE
# ============================================================================


@router.post(
    "",
    response_model=DraftSimulationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_draft_simulation(
    payload: DraftSimulationCreate,
    service: SimulationService,
) -> DraftSimulationCreateResponse:
    """Create a new persistent Fantasy IQ mock draft."""

    try:
        return service.create_simulation(
            payload=payload,
        )

    except HTTPException:
        raise

    except Exception:
        service.database.rollback()
        raise


# ============================================================================
# GET STATE
# ============================================================================


@router.get(
    "/{simulation_id}",
    response_model=DraftSimulationStateResponse,
)
def get_draft_simulation(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationStateResponse:
    """Return the complete current state of one simulated draft."""

    simulation = service.get_simulation(
        simulation_id
    )

    return service.build_state_response(
        simulation
    )


# ============================================================================
# ADVANCE CPU PICKS
# ============================================================================


@router.post(
    "/{simulation_id}/advance",
    response_model=DraftSimulationAdvanceResponse,
)
def advance_draft_simulation(
    simulation_id: int,
    payload: DraftSimulationAdvanceRequest,
    service: SimulationService,
) -> DraftSimulationAdvanceResponse:
    """
    Automatically run CPU selections until the user's next turn.

    The simulator stops when:
    - the user is on the clock;
    - the draft completes;
    - max_cpu_picks is reached.
    """

    return service.advance_until_user_pick(
        simulation_id=simulation_id,
        max_cpu_picks=(
            payload.max_cpu_picks
        ),
    )


# ============================================================================
# USER PICK
# ============================================================================


@router.post(
    "/{simulation_id}/pick",
    response_model=DraftSimulationUserPickResponse,
)
def draft_user_player(
    simulation_id: int,
    payload: DraftSimulationUserPickRequest,
    service: SimulationService,
) -> DraftSimulationUserPickResponse:
    """Draft one available player for the user's simulated team."""

    return service.draft_user_player(
        simulation_id=simulation_id,
        player_id=payload.player_id,
    )


# ============================================================================
# RECOMMENDATION
# ============================================================================


@router.get(
    "/{simulation_id}/recommendation",
    response_model=DraftSimulationRecommendationResponse,
)
def get_draft_recommendation(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationRecommendationResponse:
    """
    Return the Fantasy IQ Draft Assistant recommendation for the current pick.

    A recommendation is only returned when the user's team is on the clock.
    """

    return service.get_user_recommendation(
        simulation_id=simulation_id,
    )


# ============================================================================
# UNDO
# ============================================================================


@router.post(
    "/{simulation_id}/undo",
    response_model=DraftSimulationStateResponse,
)
def undo_last_simulation_pick(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationStateResponse:
    """Undo the most recent pick in the simulation."""

    return service.undo_last_pick(
        simulation_id=simulation_id,
    )


# ============================================================================
# RESET
# ============================================================================


@router.post(
    "/{simulation_id}/reset",
    response_model=DraftSimulationStateResponse,
)
def reset_draft_simulation(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationStateResponse:
    """Delete all picks and restart the mock draft from pick one."""

    return service.reset_simulation(
        simulation_id=simulation_id,
    )


# ============================================================================
# CANCEL
# ============================================================================


@router.post(
    "/{simulation_id}/cancel",
    response_model=DraftSimulationStateResponse,
)
def cancel_draft_simulation(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationStateResponse:
    """Cancel an active mock draft."""

    return service.cancel_simulation(
        simulation_id=simulation_id,
    )


# ============================================================================
# SUMMARY
# ============================================================================


@router.get(
    "/{simulation_id}/summary",
    response_model=DraftSimulationSummary,
)
def get_draft_simulation_summary(
    simulation_id: int,
    service: SimulationService,
) -> DraftSimulationSummary:
    """Return a compact summary of the mock draft."""

    return service.build_summary(
        simulation_id=simulation_id,
    )


# ============================================================================
# DRAFT GRADE
# ============================================================================


@router.get(
    "/{simulation_id}/grade",
    response_model=dict,
)
def get_draft_grade(
    simulation_id: int,
    service: SimulationService,
) -> dict:
    """
    Return the deterministic Fantasy IQ draft grade.

    The grade evaluates roster construction and league-aware team balance.
    """

    return service.grade_user_draft(
        simulation_id=simulation_id,
    )


# ============================================================================
# CPU OPPONENT PERSONALITIES
# ============================================================================


@router.get(
    "/{simulation_id}/opponents",
    response_model=dict[int, str],
)
def get_simulation_opponent_styles(
    simulation_id: int,
    service: SimulationService,
) -> dict[int, str]:
    """
    Return the CPU drafting personality assigned to each simulated team.

    CPU personalities remain stable when the draft is refreshed or resumed.
    """

    return service.get_opponent_styles(
        simulation_id=simulation_id,
    )
