"""Claim draft position 1 for native league commissioners.

Run from the backend directory:

    python -m scripts.claim_commissioner_spots
    python -m scripts.claim_commissioner_spots --commit
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from uuid import UUID

import models  # noqa: F401
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from models.fantasy_league import FantasyLeague
from models.fantasy_team import FantasyTeam
from services.league_settings import claim_commissioner_league_spot


@dataclass(frozen=True)
class CommissionerSpotPlanItem:
    """One league that needs commissioner spot repair."""

    league_id: int
    league_name: str
    commissioner_user_id: UUID
    current_spot_one_team_id: int | None
    commissioner_team_id: int | None
    commissioner_draft_position: int | None


def collect_commissioner_spot_plan(
    *,
    database: Session,
) -> list[CommissionerSpotPlanItem]:
    """Collect native leagues where spot 1 is not owned by the commissioner."""
    leagues = database.scalars(
        select(FantasyLeague)
        .where(
            FantasyLeague.provider == "fantasy_iq",
            FantasyLeague.commissioner_user_id.is_not(None),
        )
        .order_by(FantasyLeague.id)
    ).all()

    plan: list[CommissionerSpotPlanItem] = []
    for league in leagues:
        commissioner_user_id = league.commissioner_user_id
        if commissioner_user_id is None:
            continue

        commissioner_team = database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == league.id,
                FantasyTeam.user_id == commissioner_user_id,
            )
        )
        spot_one_team = database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == league.id,
                FantasyTeam.draft_position == 1,
            )
        )

        spot_one_owned_by_commissioner = (
            spot_one_team is not None
            and str(spot_one_team.user_id) == str(commissioner_user_id)
        )
        commissioner_needs_spot = (
            commissioner_team is None
            or commissioner_team.draft_position != 1
        )

        if (
            not spot_one_owned_by_commissioner
            or commissioner_needs_spot
        ):
            plan.append(
                CommissionerSpotPlanItem(
                    league_id=league.id,
                    league_name=league.name,
                    commissioner_user_id=commissioner_user_id,
                    current_spot_one_team_id=(
                        spot_one_team.id
                        if spot_one_team is not None
                        else None
                    ),
                    commissioner_team_id=(
                        commissioner_team.id
                        if commissioner_team is not None
                        else None
                    ),
                    commissioner_draft_position=(
                        commissioner_team.draft_position
                        if commissioner_team is not None
                        else None
                    ),
                )
            )

    return plan


def execute_commissioner_spot_plan(
    *,
    database: Session,
    plan: list[CommissionerSpotPlanItem],
) -> None:
    """Apply commissioner spot ownership repairs."""
    for item in plan:
        league = database.get(
            FantasyLeague,
            item.league_id,
        )
        if (
            league is None
            or league.commissioner_user_id is None
        ):
            continue

        claim_commissioner_league_spot(
            database=database,
            league=league,
            commissioner_user_id=league.commissioner_user_id,
        )

    database.commit()


def print_plan(
    plan: list[CommissionerSpotPlanItem],
) -> None:
    """Print a human-readable commissioner spot repair plan."""
    if not plan:
        print("No native leagues need commissioner spot repair.")
        return

    print("Native leagues selected for commissioner spot repair:")
    for item in plan:
        print(
            f"- League {item.league_id} ({item.league_name}): "
            f"commissioner={item.commissioner_user_id}, "
            f"spot_one_team={item.current_spot_one_team_id}, "
            f"commissioner_team={item.commissioner_team_id}, "
            f"commissioner_position={item.commissioner_draft_position}"
        )


def main() -> None:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description=(
            "Ensure every native Fantasy IQ commissioner owns draft spot 1."
        )
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Actually apply commissioner spot repairs.",
    )
    args = parser.parse_args()

    database = SessionLocal()
    try:
        plan = collect_commissioner_spot_plan(
            database=database,
        )
        print_plan(
            plan,
        )

        if not args.commit:
            print("DRY RUN only. Re-run with --commit to apply.")
            return

        execute_commissioner_spot_plan(
            database=database,
            plan=plan,
        )
        print("Commissioner spot repair committed.")
    finally:
        database.close()


if __name__ == "__main__":
    main()
