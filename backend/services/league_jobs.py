"""Idempotent entry points for scheduled native-league maintenance."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.fantasy_league import FantasyLeague
from models.league_season import LeagueMatchup
from services.league_season import (
    build_matchup_response,
    process_due_trade_reviews,
    process_waivers,
    require_native_league,
)


def recalculate_open_matchups(
    *, database: Session, league_id: int, week: int | None = None
) -> int:
    """Recalculate all non-final matchup totals from starter lineups."""
    league = require_native_league(database, league_id)
    statement = select(LeagueMatchup).where(
        LeagueMatchup.league_id == league.id,
        LeagueMatchup.season == league.season,
        LeagueMatchup.status != "final",
    )
    if week is not None:
        statement = statement.where(LeagueMatchup.week == week)
    matchups = list(database.scalars(statement).all())
    for matchup in matchups:
        build_matchup_response(database, league, matchup, recalculate=True)
    return len(matchups)


def process_expired_trade_reviews(
    *, database: Session, league_id: int, now: datetime | None = None
) -> tuple[int, int]:
    """Execute valid review-window trades once their veto window expires."""
    return process_due_trade_reviews(
        database=database, league_id=league_id, now=now
    )


def run_league_maintenance(
    *, database: Session, league_id: int, now: datetime | None = None
) -> dict[str, int]:
    """Run repeat-safe waiver, trade-review, and live-scoring jobs."""
    waiver_result = process_waivers(
        database=database,
        league_id=league_id,
        now=now,
    )
    completed_trades, invalidated_trades = process_expired_trade_reviews(
        database=database,
        league_id=league_id,
        now=now,
    )
    recalculated = recalculate_open_matchups(
        database=database,
        league_id=league_id,
    )
    return {
        "processed_waiver_claims": waiver_result.processed_claims,
        "successful_waiver_claims": waiver_result.successful_claims,
        "completed_trades": completed_trades,
        "invalidated_trades": invalidated_trades,
        "recalculated_matchups": recalculated,
    }


def native_league_ids(database: Session) -> list[int]:
    return list(
        database.scalars(
            select(FantasyLeague.id).where(
                FantasyLeague.provider == "fantasy_iq",
                FantasyLeague.status != "deleted",
            )
        ).all()
    )
