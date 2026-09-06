"""API routes for multiplayer Fantasy IQ league draft rooms."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from models.user import User
from schemas.league_draft_room import (
    LeagueDraftCommissionerPickCreate,
    LeagueDraftDeleteResponse,
    LeagueDraftPickCreate,
    LeagueDraftRoomStateResponse,
)
from services.league_draft_room import (
    complete_league_draft,
    delete_league_draft,
    get_league_draft_room_state,
    pause_league_draft,
    record_commissioner_override_pick,
    record_league_draft_pick,
    reset_league_draft,
    resume_league_draft,
    undo_league_draft_pick,
)


router = APIRouter(
    prefix="/leagues",
    tags=["League Draft Room"],
)


@router.get(
    "/{league_id}/draft-room",
    response_model=LeagueDraftRoomStateResponse,
)
def get_draft_room_state(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Return server-authoritative multiplayer draft room state."""
    return get_league_draft_room_state(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.post(
    "/{league_id}/draft-room/picks",
    response_model=LeagueDraftRoomStateResponse,
)
def make_draft_room_pick(
    league_id: int,
    payload: LeagueDraftPickCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Draft one player as the team currently on the clock."""
    return record_league_draft_pick(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
        player_id=payload.player_id,
    )


@router.post(
    "/{league_id}/draft-room/commissioner-picks",
    response_model=LeagueDraftRoomStateResponse,
)
def make_commissioner_draft_room_pick(
    league_id: int,
    payload: LeagueDraftCommissionerPickCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Draft one player as a commissioner override."""
    return record_commissioner_override_pick(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
        player_id=payload.player_id,
        fantasy_team_id=payload.fantasy_team_id,
    )


@router.post(
    "/{league_id}/draft-room/pause",
    response_model=LeagueDraftRoomStateResponse,
)
def pause_draft_room(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Pause a league draft as commissioner."""
    return pause_league_draft(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.post(
    "/{league_id}/draft-room/resume",
    response_model=LeagueDraftRoomStateResponse,
)
def resume_draft_room(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Resume a league draft as commissioner."""
    return resume_league_draft(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.delete(
    "/{league_id}/draft-room/picks/latest",
    response_model=LeagueDraftRoomStateResponse,
)
def undo_draft_room_pick(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Undo the latest league draft pick as commissioner."""
    return undo_league_draft_pick(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.post(
    "/{league_id}/draft-room/complete",
    response_model=LeagueDraftRoomStateResponse,
)
def complete_draft_room(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """End the current league draft as commissioner."""
    return complete_league_draft(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.post(
    "/{league_id}/draft-room/reset",
    response_model=LeagueDraftRoomStateResponse,
)
def reset_draft_room(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftRoomStateResponse:
    """Reset the league draft as commissioner."""
    return reset_league_draft(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )


@router.delete(
    "/{league_id}/draft-room",
    response_model=LeagueDraftDeleteResponse,
)
def delete_draft_room(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueDraftDeleteResponse:
    """Delete the current shared league draft as commissioner."""
    return delete_league_draft(
        database=database,
        league_id=league_id,
        user_id=current_user.id,
    )
