"""Service helpers for Fantasy IQ league invitations."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.fantasy_team import FantasyTeam
from models.league_invitation import LeagueInvitation
from models.user import User
from services.league_membership_service import (
    DuplicateMembershipError,
    create_membership,
    get_membership,
    require_commissioner,
)


INVITATION_EXPIRY_DAYS = 7

VALID_INVITATION_ROLES = {
    "member",
}

VALID_INVITATION_STATUSES = {
    "pending",
    "accepted",
    "expired",
    "revoked",
}


class LeagueInvitationError(ValueError):
    """Base error for league invitation operations."""


class InvitationNotFoundError(LeagueInvitationError):
    """Raised when an invitation cannot be found."""


class InvitationExpiredError(LeagueInvitationError):
    """Raised when an invitation has expired."""


class InvitationAlreadyUsedError(LeagueInvitationError):
    """Raised when an invitation is no longer pending."""


class InvitationEmailMismatchError(LeagueInvitationError):
    """Raised when an invitation is accepted by the wrong email."""


class DuplicatePendingInvitationError(LeagueInvitationError):
    """Raised when a pending invitation already exists."""


class InvalidInvitationRoleError(LeagueInvitationError):
    """Raised when an unsupported invitation role is supplied."""


def _utc_now() -> datetime:
    """Return the current UTC datetime."""

    return datetime.now(
        timezone.utc
    )


def _normalize_email(
    email: str,
) -> str:
    """Normalize email addresses consistently."""

    return email.strip().lower()


def generate_invitation_token() -> str:
    """Generate a cryptographically secure invitation token."""

    return token_urlsafe(
        32
    )


def get_invitation_by_token(
    *,
    database: Session,
    token: str,
) -> LeagueInvitation | None:
    """Return an invitation by token if it exists."""

    return database.scalar(
        select(
            LeagueInvitation
        ).where(
            LeagueInvitation.token
            == token
        )
    )


def get_pending_invitation_for_email(
    *,
    database: Session,
    league_id: int,
    email: str,
) -> LeagueInvitation | None:
    """Return an existing pending invite for one email/league."""

    normalized_email = (
        _normalize_email(
            email
        )
    )

    return database.scalar(
        select(
            LeagueInvitation
        ).where(
            LeagueInvitation.league_id
            == league_id,
            LeagueInvitation.email
            == normalized_email,
            LeagueInvitation.status
            == "pending",
        )
    )


def create_invitation(
    *,
    database: Session,
    league_id: int,
    invited_by_user_id: UUID,
    email: str,
    role: str = "member",
    expiry_days: int = INVITATION_EXPIRY_DAYS,
    commit: bool = True,
) -> LeagueInvitation:
    """Create a new league invitation."""

    require_commissioner(
        database=database,
        league_id=league_id,
        user_id=invited_by_user_id,
    )

    normalized_email = (
        _normalize_email(
            email
        )
    )

    normalized_role = (
        role.strip().lower()
    )

    if (
        normalized_role
        not in VALID_INVITATION_ROLES
    ):
        raise InvalidInvitationRoleError(
            f"Unsupported invitation role: {role!r}"
        )

    existing_pending = (
        get_pending_invitation_for_email(
            database=database,
            league_id=league_id,
            email=normalized_email,
        )
    )

    if existing_pending:
        raise DuplicatePendingInvitationError(
            f"A pending invitation already exists "
            f"for {normalized_email} in league {league_id}."
        )

    invited_user = database.scalar(
        select(
            User
        ).where(
            User.email
            == normalized_email
        )
    )

    if invited_user is not None:
        existing_membership = (
            get_membership(
                database=database,
                league_id=league_id,
                user_id=invited_user.id,
            )
        )

        if (
            existing_membership is not None
            and existing_membership.status
            == "active"
        ):
            raise DuplicateMembershipError(
                f"{normalized_email} is already "
                f"an active member of league {league_id}."
            )

    safe_expiry_days = max(
        int(
            expiry_days
        ),
        1,
    )

    invitation = LeagueInvitation(
        league_id=league_id,
        invited_by_user_id=(
            invited_by_user_id
        ),
        email=normalized_email,
        token=generate_invitation_token(),
        role=normalized_role,
        status="pending",
        expires_at=(
            _utc_now()
            + timedelta(
                days=safe_expiry_days
            )
        ),
    )

    database.add(
        invitation
    )

    if commit:
        database.commit()
        database.refresh(
            invitation
        )

    else:
        database.flush()

    return invitation


def validate_invitation(
    *,
    invitation: LeagueInvitation,
) -> None:
    """Validate invitation status and expiration."""

    if (
        invitation.status
        != "pending"
    ):
        raise InvitationAlreadyUsedError(
            f"Invitation is {invitation.status!r}."
        )

    now = _utc_now()

    expires_at = (
        invitation.expires_at
    )

    if (
        expires_at.tzinfo
        is None
    ):
        expires_at = (
            expires_at.replace(
                tzinfo=timezone.utc
            )
        )

    if expires_at <= now:
        invitation.status = (
            "expired"
        )

        raise InvitationExpiredError(
            "Invitation has expired."
        )


def accept_invitation(
    *,
    database: Session,
    token: str,
    user_id: UUID,
    team_name: str | None = None,
    draft_position: int | None = None,
    favorite_nfl_team: str | None = None,
    commit: bool = True,
):
    """Accept an invitation and create membership plus an owned team."""

    invitation = (
        get_invitation_by_token(
            database=database,
            token=token,
        )
    )

    if invitation is None:
        raise InvitationNotFoundError(
            "League invitation was not found."
        )

    user = database.get(
        User,
        user_id,
    )

    if user is None:
        raise LeagueInvitationError(
            f"Fantasy IQ user {user_id} was not found."
        )

    invited_email = (
        _normalize_email(
            invitation.email
        )
    )

    user_email = (
        _normalize_email(
            user.email
        )
    )

    if (
        invited_email
        != user_email
    ):
        raise InvitationEmailMismatchError(
            "This invitation belongs to a different email address."
        )

    existing_membership = (
        get_membership(
            database=database,
            league_id=(
                invitation.league_id
            ),
            user_id=user_id,
        )
    )

    if existing_membership and existing_membership.status == "active":
        existing_team = database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == invitation.league_id,
                FantasyTeam.user_id == user_id,
            )
        )

        if existing_team is not None:
            return existing_membership, existing_team

        raise DuplicateMembershipError(
            f"User {user_id} already has a membership "
            f"in league {invitation.league_id}."
        )

    validate_invitation(
        invitation=invitation
    )

    try:
        membership = (
            create_membership(
                database=database,
                league_id=(
                    invitation.league_id
                ),
                user_id=user_id,
                role=invitation.role,
                status="active",
                commit=False,
            )
        )

        team = FantasyTeam(
            league_id=invitation.league_id,
            name=normalize_team_name(
                team_name=team_name,
                user=user,
            ),
            draft_position=None,
            user_id=user_id,
            owner_name=user.display_name,
            favorite_nfl_team=normalize_favorite_nfl_team(
                favorite_nfl_team
            ),
            is_user_team=True,
        )
        database.add(team)
        database.flush()

        invitation.status = (
            "accepted"
        )

        invitation.accepted_at = (
            _utc_now()
        )

        if commit:
            database.commit()

            database.refresh(
                invitation
            )

            database.refresh(
                membership
            )
            database.refresh(
                team
            )

        else:
            database.flush()

        return membership, team

    except Exception:
        database.rollback()
        raise


def normalize_team_name(
    *,
    team_name: str | None,
    user: User,
) -> str:
    """Return a cleaned fantasy team name for invitation onboarding."""

    if team_name and team_name.strip():
        return team_name.strip()[:150]

    return f"{user.display_name}'s Team"[:150]


def normalize_favorite_nfl_team(
    favorite_nfl_team: str | None,
) -> str | None:
    """Normalize an optional favorite NFL team abbreviation."""

    if favorite_nfl_team is None:
        return None

    normalized = favorite_nfl_team.strip().upper()

    return normalized or None
