"""API routes for accepting Fantasy IQ league invitations."""

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from models.fantasy_league import FantasyLeague
from models.fantasy_team import FantasyTeam
from models.league_invitation import LeagueInvitation
from models.user import User
from schemas.fantasy_league import (
    LeagueInvitationAcceptRequest,
    LeagueInvitationAcceptResponse,
    LeagueInvitationPreviewResponse,
    LeagueSpotResponse,
    MyLeagueInvitationResponse,
)
from services.league_invitation_service import (
    InvitationAlreadyUsedError,
    InvitationEmailMismatchError,
    InvitationExpiredError,
    InvitationNotFoundError,
    LeagueInvitationError,
    accept_invitation,
    get_invitation_by_token,
)
from services.league_membership_service import DuplicateMembershipError


router = APIRouter(
    prefix="/league-invitations",
    tags=["League Invitations"],
)


@router.get(
    "",
    response_model=list[MyLeagueInvitationResponse],
)
def list_my_league_invitations(
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MyLeagueInvitationResponse]:
    """Return pending invitations for the authenticated user's email."""

    invitations = (
        database.query(LeagueInvitation)
        .filter_by(
            email=current_user.email.lower(),
            status="pending",
        )
        .order_by(
            LeagueInvitation.id.desc()
        )
        .all()
    )

    responses: list[MyLeagueInvitationResponse] = []

    for invitation in invitations:
        league = database.get(
            FantasyLeague,
            invitation.league_id,
        )

        if league is None:
            continue

        responses.append(
            MyLeagueInvitationResponse(
                token=invitation.token,
                league_id=league.id,
                league_name=league.name,
                invited_email=invitation.email,
                status=invitation.status,
                expires_at=invitation.expires_at,
            )
        )

    return responses


@router.get(
    "/{token}",
    response_model=LeagueInvitationPreviewResponse,
)
def preview_league_invitation(
    token: str,
    database: Session = Depends(get_db),
) -> LeagueInvitationPreviewResponse:
    """Return public-safe invitation details before authentication."""

    invitation = get_invitation_by_token(
        database=database,
        token=token,
    )

    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="League invitation was not found.",
        )

    league = database.get(
        FantasyLeague,
        invitation.league_id,
    )

    if league is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="League was not found.",
        )

    teams = database.query(FantasyTeam).filter_by(
        league_id=league.id,
    ).all()
    claimed_spots = {
        team.draft_position: team
        for team in teams
        if team.draft_position is not None
    }

    return LeagueInvitationPreviewResponse(
        league_id=league.id,
        league_name=league.name,
        season=league.season,
        team_count=league.team_count,
        scoring_format=league.scoring_format,
        draft_type=league.draft_type,
        invited_email=invitation.email,
        status=invitation.status,
        expires_at=invitation.expires_at,
        spots=[
            LeagueSpotResponse(
                draft_position=position,
                is_available=position not in claimed_spots,
                team_name=(
                    claimed_spots[position].name
                    if position in claimed_spots
                    else None
                ),
            )
            for position in range(1, league.team_count + 1)
        ],
    )


@router.post(
    "/{token}/accept",
    response_model=LeagueInvitationAcceptResponse,
)
def accept_league_invitation(
    token: str,
    payload: LeagueInvitationAcceptRequest | None = Body(
        default=None
    ),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueInvitationAcceptResponse:
    """Accept one invitation for the authenticated user."""
    try:
        membership, team = accept_invitation(
            database=database,
            token=token,
            user_id=current_user.id,
            team_name=payload.team_name if payload else None,
            draft_position=payload.draft_position if payload else None,
            favorite_nfl_team=(
                payload.favorite_nfl_team if payload else None
            ),
        )
    except InvitationNotFoundError as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvitationEmailMismatchError as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except (
        InvitationAlreadyUsedError,
        InvitationExpiredError,
        DuplicateMembershipError,
        LeagueInvitationError,
    ) as exc:
        database.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return LeagueInvitationAcceptResponse(
        league_id=membership.league_id,
        membership_id=membership.id,
        role=membership.role,
        status=membership.status,
        team_id=team.id,
        team_name=team.name,
        draft_position=team.draft_position,
        favorite_nfl_team=team.favorite_nfl_team,
    )
