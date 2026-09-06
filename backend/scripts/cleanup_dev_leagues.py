"""Dry-run cleanup for old development fantasy leagues.

Run from the backend directory:

    python -m scripts.cleanup_dev_leagues
    python -m scripts.cleanup_dev_leagues --commit

The script never runs automatically. League 19 is preserved by default.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import models  # noqa: F401
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from models.draft_pick import DraftPick
from models.draft_session import DraftSession
from models.draft_simulation import DraftSimulation
from models.draft_simulation_pick import DraftSimulationPick
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.league_invitation import LeagueInvitation
from models.league_membership import LeagueMembership


DEFAULT_KEEP_LEAGUE_ID = 19


@dataclass(frozen=True)
class CleanupPlan:
    """Rows selected for development league cleanup."""

    keep_league_id: int
    league_ids: list[int]
    team_ids: list[int]
    roster_player_count: int
    membership_count: int
    invitation_count: int
    draft_session_ids: list[int]
    draft_pick_count: int
    draft_simulation_ids: list[int]
    draft_simulation_pick_count: int


def collect_cleanup_plan(
    *,
    database: Session,
    keep_league_id: int = DEFAULT_KEEP_LEAGUE_ID,
) -> CleanupPlan:
    """Collect league-linked development rows that would be deleted."""
    league_ids = list(
        database.scalars(
            select(FantasyLeague.id)
            .where(FantasyLeague.id != keep_league_id)
            .order_by(FantasyLeague.id)
        ).all()
    )

    team_ids = list(
        database.scalars(
            select(FantasyTeam.id)
            .where(FantasyTeam.league_id.in_(league_ids))
            .order_by(FantasyTeam.id)
        ).all()
    )

    draft_session_ids = list(
        database.scalars(
            select(DraftSession.id)
            .where(DraftSession.league_id.in_(league_ids))
            .order_by(DraftSession.id)
        ).all()
    )

    draft_simulation_ids = list(
        database.scalars(
            select(DraftSimulation.id)
            .where(DraftSimulation.league_id.in_(league_ids))
            .order_by(DraftSimulation.id)
        ).all()
    )

    return CleanupPlan(
        keep_league_id=keep_league_id,
        league_ids=league_ids,
        team_ids=team_ids,
        roster_player_count=count_rows(
            database,
            FantasyRosterPlayer,
            FantasyRosterPlayer.fantasy_team_id.in_(team_ids),
            team_ids,
        ),
        membership_count=count_rows(
            database,
            LeagueMembership,
            LeagueMembership.league_id.in_(league_ids),
            league_ids,
        ),
        invitation_count=count_rows(
            database,
            LeagueInvitation,
            LeagueInvitation.league_id.in_(league_ids),
            league_ids,
        ),
        draft_session_ids=draft_session_ids,
        draft_pick_count=count_rows(
            database,
            DraftPick,
            DraftPick.draft_session_id.in_(draft_session_ids),
            draft_session_ids,
        ),
        draft_simulation_ids=draft_simulation_ids,
        draft_simulation_pick_count=count_rows(
            database,
            DraftSimulationPick,
            DraftSimulationPick.simulation_id.in_(draft_simulation_ids),
            draft_simulation_ids,
        ),
    )


def execute_cleanup_plan(
    *,
    database: Session,
    plan: CleanupPlan,
) -> None:
    """Delete only rows identified by a cleanup plan."""
    if not plan.league_ids:
        return

    if plan.draft_simulation_ids:
        database.execute(
            delete(DraftSimulationPick).where(
                DraftSimulationPick.simulation_id.in_(
                    plan.draft_simulation_ids
                )
            )
        )
        database.execute(
            delete(DraftSimulation).where(
                DraftSimulation.id.in_(
                    plan.draft_simulation_ids
                )
            )
        )

    if plan.draft_session_ids:
        database.execute(
            delete(DraftPick).where(
                DraftPick.draft_session_id.in_(
                    plan.draft_session_ids
                )
            )
        )
        database.execute(
            delete(DraftSession).where(
                DraftSession.id.in_(
                    plan.draft_session_ids
                )
            )
        )

    if plan.team_ids:
        database.execute(
            delete(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id.in_(
                    plan.team_ids
                )
            )
        )
        database.execute(
            delete(FantasyTeam).where(
                FantasyTeam.id.in_(plan.team_ids)
            )
        )

    database.execute(
        delete(LeagueInvitation).where(
            LeagueInvitation.league_id.in_(plan.league_ids)
        )
    )
    database.execute(
        delete(LeagueMembership).where(
            LeagueMembership.league_id.in_(plan.league_ids)
        )
    )
    database.execute(
        delete(FantasyLeague).where(
            FantasyLeague.id.in_(plan.league_ids)
        )
    )
    database.commit()


def count_rows(
    database: Session,
    model,
    criterion,
    values: list[int],
) -> int:
    """Count rows for one SQLAlchemy criterion."""
    if not values:
        return 0

    return int(
        database.scalar(
            select(func.count()).select_from(model).where(criterion)
        )
        or 0
    )


def print_plan(plan: CleanupPlan) -> None:
    """Print a human-readable cleanup plan."""
    print(f"Keeping league: {plan.keep_league_id}")
    print(f"Leagues selected for deletion: {plan.league_ids}")
    print(f"Fantasy teams: {plan.team_ids}")
    print(f"Roster rows: {plan.roster_player_count}")
    print(f"Membership rows: {plan.membership_count}")
    print(f"Invitation rows: {plan.invitation_count}")
    print(f"Draft sessions: {plan.draft_session_ids}")
    print(f"Draft picks: {plan.draft_pick_count}")
    print(f"Draft simulations: {plan.draft_simulation_ids}")
    print(
        "Draft simulation picks: "
        f"{plan.draft_simulation_pick_count}"
    )


def main() -> None:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="Clean up old development fantasy leagues."
    )
    parser.add_argument(
        "--keep-league-id",
        type=int,
        default=DEFAULT_KEEP_LEAGUE_ID,
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Actually delete selected development league rows.",
    )
    args = parser.parse_args()

    database = SessionLocal()
    try:
        plan = collect_cleanup_plan(
            database=database,
            keep_league_id=args.keep_league_id,
        )
        print_plan(plan)

        if not args.commit:
            print("DRY RUN only. Re-run with --commit to delete.")
            return

        execute_cleanup_plan(
            database=database,
            plan=plan,
        )
        print("Cleanup committed.")
    finally:
        database.close()


if __name__ == "__main__":
    main()
