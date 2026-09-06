"""NFL matchup context for Fantasy IQ."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from models.game import Game


def get_team_game(
    *,
    database: Session,
    team: str,
    season: int,
    week: int,
) -> Game | None:
    """Return the scheduled game for a team in a given week."""

    statement = (
        select(Game)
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

    return database.scalar(
        statement
    )


def build_game_context(
    *,
    game: Game | None,
    team: str | None,
    season: int,
    week: int,
    is_bye_week: bool | None,
) -> dict:
    """Build normalized player game context."""

    if game is None:
        return {
            "available": False,
            "game_id": None,
            "season": season,
            "week": week,
            "team": team,
            "opponent": None,
            "home_away": "unknown",
            "gameday": None,
            "gametime": None,
            "days_rest": None,
            "is_division_game": None,
            "spread_line": None,
            "total_line": None,
            "team_moneyline": None,
            "is_bye_week": is_bye_week,
        }

    if team == game.home_team:
        opponent = game.away_team
        home_away = "home"
        days_rest = game.home_rest
        team_moneyline = game.home_moneyline

    elif team == game.away_team:
        opponent = game.home_team
        home_away = "away"
        days_rest = game.away_rest
        team_moneyline = game.away_moneyline

    else:
        opponent = None
        home_away = "unknown"
        days_rest = None
        team_moneyline = None

    return {
        "available": True,
        "game_id": game.game_id,
        "season": season,
        "week": week,
        "team": team,
        "opponent": opponent,
        "home_away": home_away,
        "gameday": (
            game.gameday.isoformat()
            if game.gameday
            else None
        ),
        "gametime": (
            game.gametime.isoformat()
            if game.gametime
            else None
        ),
        "days_rest": days_rest,
        "is_division_game": game.div_game,
        "spread_line": game.spread_line,
        "total_line": game.total_line,
        "team_moneyline": team_moneyline,
        "is_bye_week": is_bye_week,
    }