"""Fantasy league settings service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import select

from models.fantasy_league import FantasyLeague
from models.fantasy_team import FantasyTeam
from models.league_membership import LeagueMembership
from models.league_season import LeagueSeason
from models.user import User
from schemas.fantasy_league import (
    FantasyLeagueCreate,
    FantasyLeagueUpdate,
)
from services.league_membership_service import (
    create_membership,
)


def create_fantasy_league(
    *,
    database: Session,
    payload: FantasyLeagueCreate,
    commissioner_user_id: UUID | None = None,
) -> FantasyLeague:
    """Create a fantasy league with configurable settings."""

    values = payload.model_dump()

    if commissioner_user_id is not None:
        values["commissioner_user_id"] = commissioner_user_id
        values["provider"] = "fantasy_iq"

    league = FantasyLeague(
        **values
    )
    normalize_league_settings(
        league,
    )

    try:
        database.add(
            league,
        )
        database.flush()

        if commissioner_user_id is not None:
            create_membership(
                database=database,
                league_id=league.id,
                user_id=commissioner_user_id,
                role="commissioner",
                status="active",
                commit=False,
            )
            claim_commissioner_league_spot(
                database=database,
                league=league,
                commissioner_user_id=commissioner_user_id,
            )

        database.commit()
        database.refresh(
            league,
        )
    except Exception:
        database.rollback()
        raise

    return league


def claim_commissioner_league_spot(
    *,
    database: Session,
    league: FantasyLeague,
    commissioner_user_id: UUID,
) -> FantasyTeam:
    """Ensure the commissioner has a team without assigning draft order."""
    commissioner = database.get(
        User,
        commissioner_user_id,
    )
    display_name = get_commissioner_display_name(
        commissioner,
    )

    commissioner_team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league.id,
            FantasyTeam.user_id == commissioner_user_id,
        )
    )
    if commissioner_team is None:
        commissioner_team = FantasyTeam(
            league_id=league.id,
            name=get_default_commissioner_team_name(display_name),
            draft_position=None,
            user_id=commissioner_user_id,
            owner_name=display_name,
            favorite_nfl_team=(
                commissioner.favorite_nfl_team
                if commissioner is not None
                else None
            ),
            is_user_team=True,
        )
        database.add(
            commissioner_team,
        )
    else:
        commissioner_team.draft_position = None
        commissioner_team.owner_name = (
            commissioner_team.owner_name
            or display_name
        )
        commissioner_team.favorite_nfl_team = (
            commissioner_team.favorite_nfl_team
            or (
                commissioner.favorite_nfl_team
                if commissioner is not None
                else None
            )
        )
        commissioner_team.is_user_team = True

    database.flush()
    return commissioner_team


def get_commissioner_display_name(
    commissioner: User | None,
) -> str:
    """Return a display-safe commissioner name."""
    if (
        commissioner is not None
        and commissioner.display_name
        and commissioner.display_name.strip()
    ):
        return commissioner.display_name.strip()

    return "Commissioner"


def get_default_commissioner_team_name(
    display_name: str,
) -> str:
    """Return the default team name for a newly created commissioner team."""
    return f"{display_name}'s Team"[:150]


def list_fantasy_leagues(
    *,
    database: Session,
) -> list[FantasyLeague]:
    """Return fantasy leagues newest first.

    This currently returns every league. Auth/membership filtering will be
    connected by the native ownership workstream.
    """
    statement = select(FantasyLeague).order_by(
        FantasyLeague.id.desc(),
    )

    return list(database.scalars(statement).all())


def list_fantasy_leagues_for_user(
    *,
    database: Session,
    user_id: UUID,
) -> list[tuple[FantasyLeague, LeagueMembership]]:
    """Return active leagues for one authenticated user newest first."""
    statement = (
        select(FantasyLeague, LeagueMembership)
        .join(
            LeagueMembership,
            LeagueMembership.league_id
            == FantasyLeague.id,
        )
        .where(
            LeagueMembership.user_id == user_id,
            LeagueMembership.status == "active",
        )
        .order_by(
            FantasyLeague.id.desc(),
        )
    )

    return list(database.execute(statement).all())


def get_fantasy_league(
    *,
    database: Session,
    league_id: int,
) -> FantasyLeague:
    """Return one fantasy league."""

    league = database.get(
        FantasyLeague,
        league_id,
    )

    if league is None:
        raise ValueError(
            f"Fantasy league {league_id} was not found."
        )

    return league


def update_fantasy_league(
    *,
    database: Session,
    league_id: int,
    payload: FantasyLeagueUpdate,
    commit: bool = True,
) -> FantasyLeague:
    """Update configurable fantasy league settings."""

    league = get_fantasy_league(
        database=database,
        league_id=league_id,
    )

    update_values = payload.model_dump(
        exclude_unset=True,
    )

    validate_lifecycle_setting_changes(
        database=database,
        league=league,
        update_values=update_values,
    )

    for field_name, value in update_values.items():
        setattr(
            league,
            field_name,
            value,
        )

    normalize_league_settings(
        league,
    )

    if commit:
        database.commit()
    else:
        database.flush()
    database.refresh(
        league,
    )

    return league


DRAFT_LOCKED_FIELDS = {
    "season",
    "team_count",
    "qb_slots",
    "rb_slots",
    "wr_slots",
    "te_slots",
    "flex_slots",
    "superflex_slots",
    "dst_slots",
    "bench_slots",
    "ir_slots",
    "draft_type",
    "draft_rounds",
    "draft_pick_seconds",
    "draft_scheduled_at",
    "draft_order_type",
}

SEASON_LOCKED_FIELDS = DRAFT_LOCKED_FIELDS | {
    "season",
    "scoring_format",
    "reception_points",
    "passing_yards_per_point",
    "passing_td_points",
    "interception_points",
    "rushing_yards_per_point",
    "rushing_td_points",
    "receiving_yards_per_point",
    "receiving_td_points",
}

SYSTEM_MANAGED_FIELDS = {
    "status",
    "draft_status",
    "draft_order_locked",
}


def validate_lifecycle_setting_changes(
    *,
    database: Session,
    league: FantasyLeague,
    update_values: dict,
) -> None:
    """Prevent configuration edits that would corrupt draft/season history."""
    changed_values = {
        field_name: value
        for field_name, value in update_values.items()
        if getattr(league, field_name, None) != value
    }
    attempted_system_fields = SYSTEM_MANAGED_FIELDS.intersection(changed_values)
    if attempted_system_fields:
        raise ValueError(
            f"League setting locked: {sorted(attempted_system_fields)[0]} is updated automatically."
        )

    if league.draft_status in {"scheduled", "live", "paused", "complete"}:
        attempted = DRAFT_LOCKED_FIELDS.intersection(changed_values)
        if attempted:
            raise ValueError(
                f"League setting locked after draft start: {sorted(attempted)[0]}."
            )

    season = database.scalar(
        select(LeagueSeason).where(
            LeagueSeason.league_id == league.id,
            LeagueSeason.season == league.season,
        )
    )
    if season is not None and season.status in {"regular", "playoffs", "complete"}:
        attempted = SEASON_LOCKED_FIELDS.intersection(changed_values)
        if attempted:
            raise ValueError(
                f"League setting locked after the season begins: {sorted(attempted)[0]}."
            )
    if season is not None and season.status in {"playoffs", "complete"}:
        attempted = {"playoff_team_count", "playoff_start_week"}.intersection(changed_values)
        if attempted:
            raise ValueError(
                f"League setting locked after playoff seeding: {sorted(attempted)[0]}."
            )


def normalize_league_settings(
    league: FantasyLeague,
) -> None:
    """Normalize dependent settings before saving a league."""
    if (
        league.use_faab
        and league.faab_budget is None
    ):
        league.faab_budget = 100

    if not league.use_faab:
        league.faab_budget = None

    if (
        league.playoff_team_count is not None
        and league.playoff_team_count
        > league.team_count
    ):
        raise ValueError(
            "playoff_team_count cannot exceed team_count."
        )

    league.draft_rounds = minimum_draft_rounds(league)


def minimum_draft_rounds(
    league: FantasyLeague,
) -> int:
    """Return the exact rounds needed to fill every configured roster slot."""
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
