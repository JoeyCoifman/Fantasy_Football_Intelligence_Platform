"""Bye-week detection for Fantasy IQ."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from models.game import Game


def determine_bye_week(
    *,
    database: Session,
    team: str | None,
    season: int,
    week: int,
) -> bool | None:
    """
    Determine whether a team is on bye.

    None means the schedule does not contain enough information to make
    the determination reliably.
    """

    if not team:
        return None

    total_games_this_week = (
        database.scalar(
            select(
                func.count(
                    Game.game_id
                )
            ).where(
                Game.season == season,
                Game.week == week,
                Game.game_type == "REG",
            )
        )
        or 0
    )

    if total_games_this_week == 0:
        return None

    team_game = database.scalar(
        select(
            Game.game_id
        )
        .where(
            Game.season == season,
            Game.week == week,
            Game.game_type == "REG",
            or_(
                Game.home_team == team,
                Game.away_team == team,
            ),
        )
        .limit(1)
    )

    return team_game is None