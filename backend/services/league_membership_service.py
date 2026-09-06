"""Service helpers for Fantasy IQ league memberships."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.fantasy_league import FantasyLeague
from models.league_membership import LeagueMembership


VALID_MEMBERSHIP_ROLES = {
    "commissioner",
    "member",
}

VALID_MEMBERSHIP_STATUSES = {
    "active",
    "pending",
    "removed",
}


class LeagueMembershipError(ValueError):
    """Base error for league membership operations."""


class LeagueNotFoundError(LeagueMembershipError):
    """Raised when a league does not exist."""


class MembershipNotFoundError(LeagueMembershipError):
    """Raised when a membership does not exist."""


class DuplicateMembershipError(LeagueMembershipError):
    """Raised when a user already belongs to a league."""


class InvalidMembershipRoleError(LeagueMembershipError):
    """Raised when an unsupported membership role is supplied."""


class InvalidMembershipStatusError(LeagueMembershipError):
    """Raised when an unsupported membership status is supplied."""


def get_league(
    *,
    database: Session,
    league_id: int,
) -> FantasyLeague:
    """Return a Fantasy IQ league or raise if it does not exist."""

    league = database.get(
        FantasyLeague,
        league_id,
    )

    if league is None:
        raise LeagueNotFoundError(
            f"Fantasy league {league_id} was not found."
        )

    return league


def get_membership(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueMembership | None:
    """Return one user's membership in a league if it exists."""

    return database.scalar(
        select(LeagueMembership).where(
            LeagueMembership.league_id
            == league_id,
            LeagueMembership.user_id
            == user_id,
        )
    )


def require_membership(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    active_only: bool = True,
) -> LeagueMembership:
    """
    Return a membership or raise if the user is not an allowed league member.

    By default, only active memberships are accepted.
    """

    membership = get_membership(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )

    if membership is None:
        raise MembershipNotFoundError(
            f"User {user_id} is not a member of league {league_id}."
        )

    if (
        active_only
        and membership.status != "active"
    ):
        raise MembershipNotFoundError(
            f"User {user_id} does not have an active membership "
            f"in league {league_id}."
        )

    return membership


def is_active_member(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> bool:
    """Return whether the user has an active membership in the league."""

    membership = get_membership(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )

    return bool(
        membership
        and membership.status == "active"
    )


def is_commissioner(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> bool:
    """
    Return whether the user is the active commissioner of the league.

    The function checks both the membership role and the league's
    commissioner_user_id so the two ownership representations remain aligned.
    """

    membership = get_membership(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )

    if (
        membership is None
        or membership.status != "active"
        or membership.role != "commissioner"
    ):
        return False

    league = database.get(
        FantasyLeague,
        league_id,
    )

    if league is None:
        return False

    return (
        league.commissioner_user_id
        == user_id
    )


def require_commissioner(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueMembership:
    """Return commissioner membership or raise if the user lacks permission."""

    membership = require_membership(
        database=database,
        league_id=league_id,
        user_id=user_id,
        active_only=True,
    )

    league = get_league(
        database=database,
        league_id=league_id,
    )

    if (
        membership.role != "commissioner"
        or league.commissioner_user_id
        != user_id
    ):
        raise MembershipNotFoundError(
            f"User {user_id} is not the commissioner of league {league_id}."
        )

    return membership


def list_league_memberships(
    *,
    database: Session,
    league_id: int,
    active_only: bool = False,
) -> list[LeagueMembership]:
    """Return memberships for one league."""

    statement = (
        select(LeagueMembership)
        .where(
            LeagueMembership.league_id
            == league_id
        )
        .order_by(
            LeagueMembership.id
        )
    )

    if active_only:
        statement = statement.where(
            LeagueMembership.status
            == "active"
        )

    return list(
        database.scalars(
            statement
        ).all()
    )


def create_membership(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    role: str = "member",
    status: str = "active",
    commit: bool = True,
) -> LeagueMembership:
    """
    Create a league membership safely.

    The database unique constraint remains the final protection against
    duplicate league/user membership rows.
    """

    get_league(
        database=database,
        league_id=league_id,
    )

    normalized_role = (
        role.strip().lower()
    )

    normalized_status = (
        status.strip().lower()
    )

    if (
        normalized_role
        not in VALID_MEMBERSHIP_ROLES
    ):
        raise InvalidMembershipRoleError(
            f"Unsupported membership role: {role!r}"
        )

    if (
        normalized_status
        not in VALID_MEMBERSHIP_STATUSES
    ):
        raise InvalidMembershipStatusError(
            f"Unsupported membership status: {status!r}"
        )

    existing = get_membership(
        database=database,
        league_id=league_id,
        user_id=user_id,
    )

    if existing is not None:
        raise DuplicateMembershipError(
            f"User {user_id} already has a membership "
            f"in league {league_id}."
        )

    membership = LeagueMembership(
        league_id=league_id,
        user_id=user_id,
        role=normalized_role,
        status=normalized_status,
    )

    database.add(
        membership
    )

    if commit:
        database.commit()
        database.refresh(
            membership
        )

    else:
        database.flush()

    return membership