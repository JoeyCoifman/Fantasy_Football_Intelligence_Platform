"""League-aware configuration helpers for Fantasy IQ analytics."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from models.fantasy_league import FantasyLeague


@dataclass(frozen=True)
class LeagueAnalyticsConfig:
    """Normalized fantasy league settings used by the Analytics Engine."""

    league_id: int
    season: int
    team_count: int
    scoring_format: str

    qb_slots: int
    rb_slots: int
    wr_slots: int
    te_slots: int
    flex_slots: int
    superflex_slots: int
    dst_slots: int
    k_slots: int
    bench_slots: int
    ir_slots: int

    draft_type: str
    draft_rounds: int


def get_league_analytics_config(
    *,
    database: Session,
    league_id: int,
) -> LeagueAnalyticsConfig:
    """Load and normalize league configuration for analytics."""

    league = database.get(
        FantasyLeague,
        league_id,
    )

    if league is None:
        raise ValueError(
            f"Fantasy league {league_id} was not found."
        )

    return LeagueAnalyticsConfig(
        league_id=league.id,
        season=league.season,
        team_count=max(
            int(league.team_count),
            2,
        ),
        scoring_format=league.scoring_format,
        qb_slots=max(
            int(league.qb_slots),
            0,
        ),
        rb_slots=max(
            int(league.rb_slots),
            0,
        ),
        wr_slots=max(
            int(league.wr_slots),
            0,
        ),
        te_slots=max(
            int(league.te_slots),
            0,
        ),
        flex_slots=max(
            int(league.flex_slots),
            0,
        ),
        superflex_slots=max(
            int(league.superflex_slots),
            0,
        ),
        dst_slots=max(
            int(league.dst_slots),
            0,
        ),
        k_slots=1,
        bench_slots=max(
            int(league.bench_slots),
            0,
        ),
        ir_slots=max(
            int(league.ir_slots),
            0,
        ),
        draft_type=league.draft_type,
        draft_rounds=max(
            int(league.draft_rounds),
            1,
        ),
    )


def build_starter_requirements(
    config: LeagueAnalyticsConfig,
) -> dict[str, int]:
    """Return direct positional starter requirements."""

    return {
        "QB": config.qb_slots,
        "RB": config.rb_slots,
        "WR": config.wr_slots,
        "TE": config.te_slots,
        "DST": config.dst_slots,
        "K": config.k_slots,
    }


def calculate_replacement_ranks(
    config: LeagueAnalyticsConfig,
) -> dict[str, int]:
    """
    Calculate dynamic positional replacement cutoffs.

    These are intentionally simple V1 heuristics and should later be
    calibrated using real league data.
    """

    team_count = config.team_count

    qb_rank = (
        config.qb_slots
        + config.superflex_slots
    ) * team_count

    rb_rank = (
        config.rb_slots
        + config.flex_slots
    ) * team_count

    wr_rank = (
        config.wr_slots
        + config.flex_slots
    ) * team_count

    te_rank = (
        config.te_slots
        + max(
            config.flex_slots // 2,
            0,
        )
    ) * team_count

    dst_rank = (
        config.dst_slots
        * team_count
    )

    k_rank = (
        config.k_slots
        * team_count
    )

    return {
        "QB": max(qb_rank, 1),
        "RB": max(rb_rank, 1),
        "WR": max(wr_rank, 1),
        "TE": max(te_rank, 1),
        "DST": max(dst_rank, 1),
        "K": max(k_rank, 1),
    }
