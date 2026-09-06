"""Helpers for deriving NFL team bye weeks from stored schedules."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.game import Game
from models.team import Team


def build_team_bye_weeks(
    *,
    database: Session,
    season: int,
) -> dict[str, int]:
    """Infer NFL team bye weeks from the stored regular-season schedule."""
    games = list(
        database.execute(
            select(
                Game.week,
                Game.away_team,
                Game.home_team,
            ).where(
                Game.season == season,
                Game.game_type == "REG",
            )
        ).all()
    )

    weeks = sorted(
        {
            int(week)
            for week, _, _ in games
            if week is not None
        }
    )

    if len(weeks) < 14:
        return {}

    teams = set(
        database.scalars(
            select(Team.team_abbr)
        ).all()
    )
    played_weeks = {
        team_abbr: set()
        for team_abbr in teams
    }

    for week, away_team, home_team in games:
        if away_team in played_weeks:
            played_weeks[away_team].add(int(week))
        if home_team in played_weeks:
            played_weeks[home_team].add(int(week))

    bye_weeks: dict[str, int] = {}

    for team_abbr, team_weeks in played_weeks.items():
        missing_weeks = [
            week
            for week in weeks
            if week not in team_weeks
        ]

        if missing_weeks:
            bye_weeks[team_abbr] = missing_weeks[0]

    return bye_weeks
