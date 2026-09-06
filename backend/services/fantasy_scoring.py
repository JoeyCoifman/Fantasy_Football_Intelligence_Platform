"""Native Fantasy IQ league scoring engine."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.fantasy_league import FantasyLeague
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.fantasy_scoring import (
    FantasyPlayerWeekScore,
    FantasyScoreBreakdown,
    FantasyScoreCategoryBreakdown,
)


ROUNDING_PLACES = 2
TEAM_DEFENSE_PREFIX = "TEAM-DEF-"

DST_UNSUPPORTED_MESSAGE = (
    "Native DST scoring is not supported yet because WeeklyFantasyStat does "
    "not contain defensive touchdowns, sacks, fumbles recovered, safeties, "
    "blocked kicks, return touchdowns, or points-allowed fields."
)


def calculate_player_fantasy_points(
    weekly_stat: WeeklyFantasyStat,
    league_settings: FantasyLeague,
) -> FantasyPlayerWeekScore:
    """Calculate native league fantasy points for one weekly stat row."""
    validate_league_scoring_settings(league_settings)

    passing = calculate_passing_points(
        weekly_stat=weekly_stat,
        league_settings=league_settings,
    )
    rushing = calculate_rushing_points(
        weekly_stat=weekly_stat,
        league_settings=league_settings,
    )
    receiving = calculate_receiving_points(
        weekly_stat=weekly_stat,
        league_settings=league_settings,
    )
    kicking = calculate_kicking_points(weekly_stat)
    dst = calculate_dst_points(weekly_stat)
    warnings = []

    if not dst.supported:
        warnings.append(dst.message or DST_UNSUPPORTED_MESSAGE)

    total_points = round_score(
        passing.points
        + rushing.points
        + receiving.points
        + kicking.points
        + dst.points
    )

    return FantasyPlayerWeekScore(
        league_id=league_settings.id,
        player_id=weekly_stat.player_id,
        season=weekly_stat.season,
        week=weekly_stat.week,
        total_points=total_points,
        stat_available=True,
        source_weekly_stat_ids=source_stat_ids(weekly_stat),
        stored_fantasy_points=optional_round(
            weekly_stat.fantasy_points,
        ),
        stored_fantasy_points_ppr=optional_round(
            weekly_stat.fantasy_points_ppr,
        ),
        breakdown=FantasyScoreBreakdown(
            passing=passing,
            rushing=rushing,
            receiving=receiving,
            kicking=kicking,
            dst=dst,
        ),
        warnings=warnings,
    )


def score_player_for_week(
    *,
    database: Session,
    league_id: int,
    player_id: str,
    season: int,
    week: int,
    season_type: str | None = None,
) -> FantasyPlayerWeekScore:
    """Load a league and weekly stat rows, then score one player-week."""
    league = database.get(FantasyLeague, league_id)

    if league is None:
        raise ValueError(
            f"Fantasy league {league_id} was not found."
        )

    rows = fetch_weekly_stats_for_players(
        database=database,
        player_ids=[player_id],
        season=season,
        week=week,
        season_type=season_type,
    )

    return score_weekly_stats_for_player(
        league=league,
        player_id=player_id,
        season=season,
        week=week,
        weekly_stats=rows.get(player_id, []),
    )


def score_players_for_week(
    *,
    database: Session,
    league: FantasyLeague,
    player_ids: Iterable[str],
    season: int,
    week: int,
    season_type: str | None = None,
) -> dict[str, FantasyPlayerWeekScore]:
    """Score many players for one league/week with a single stat query."""
    normalized_player_ids = normalize_player_ids(player_ids)
    rows_by_player = fetch_weekly_stats_for_players(
        database=database,
        player_ids=normalized_player_ids,
        season=season,
        week=week,
        season_type=season_type,
    )

    return {
        player_id: score_weekly_stats_for_player(
            league=league,
            player_id=player_id,
            season=season,
            week=week,
            weekly_stats=rows_by_player.get(player_id, []),
        )
        for player_id in normalized_player_ids
    }


def score_weekly_stats_for_player(
    *,
    league: FantasyLeague,
    player_id: str,
    season: int,
    week: int,
    weekly_stats: Sequence[WeeklyFantasyStat],
) -> FantasyPlayerWeekScore:
    """Score one player from zero, one, or multiple weekly stat rows."""
    validate_league_scoring_settings(league)

    if not weekly_stats:
        return build_empty_score(
            league=league,
            player_id=player_id,
            season=season,
            week=week,
            stat_available=False,
            warnings=[
                "No WeeklyFantasyStat row is available for this player-week."
            ],
        )

    scores = [
        calculate_player_fantasy_points(
            weekly_stat=weekly_stat,
            league_settings=league,
        )
        for weekly_stat in weekly_stats
    ]

    if len(scores) == 1:
        return scores[0]

    return combine_player_week_scores(
        league=league,
        player_id=player_id,
        season=season,
        week=week,
        scores=scores,
    )


def fetch_weekly_stats_for_players(
    *,
    database: Session,
    player_ids: Sequence[str],
    season: int,
    week: int,
    season_type: str | None,
) -> dict[str, list[WeeklyFantasyStat]]:
    """Load weekly stat rows for several players in one database query."""
    if not player_ids:
        return {}

    filters = [
        WeeklyFantasyStat.player_id.in_(player_ids),
        WeeklyFantasyStat.season == season,
        WeeklyFantasyStat.week == week,
    ]

    if season_type:
        filters.append(
            WeeklyFantasyStat.season_type
            == season_type.strip().upper()
        )

    statement = (
        select(WeeklyFantasyStat)
        .where(*filters)
        .order_by(
            WeeklyFantasyStat.player_id,
            WeeklyFantasyStat.weekly_stat_id,
        )
    )

    rows_by_player: dict[str, list[WeeklyFantasyStat]] = defaultdict(list)

    for weekly_stat in database.scalars(statement).all():
        rows_by_player[weekly_stat.player_id].append(weekly_stat)

    return dict(rows_by_player)


def calculate_passing_points(
    *,
    weekly_stat: WeeklyFantasyStat,
    league_settings: FantasyLeague,
) -> FantasyScoreCategoryBreakdown:
    """Calculate passing fantasy points from league settings."""
    passing_yards_points = (
        number(weekly_stat.passing_yards)
        / float(league_settings.passing_yards_per_point)
    )
    passing_td_points = (
        number(weekly_stat.passing_tds)
        * float(league_settings.passing_td_points)
    )
    interception_points = (
        number(weekly_stat.passing_interceptions)
        * float(league_settings.interception_points)
    )

    return category(
        components={
            "passing_yards": passing_yards_points,
            "passing_tds": passing_td_points,
            "passing_interceptions": interception_points,
        }
    )


def calculate_rushing_points(
    *,
    weekly_stat: WeeklyFantasyStat,
    league_settings: FantasyLeague,
) -> FantasyScoreCategoryBreakdown:
    """Calculate rushing fantasy points from league settings."""
    rushing_yards_points = (
        number(weekly_stat.rushing_yards)
        / float(league_settings.rushing_yards_per_point)
    )
    rushing_td_points = (
        number(weekly_stat.rushing_tds)
        * float(league_settings.rushing_td_points)
    )

    return category(
        components={
            "rushing_yards": rushing_yards_points,
            "rushing_tds": rushing_td_points,
        }
    )


def calculate_receiving_points(
    *,
    weekly_stat: WeeklyFantasyStat,
    league_settings: FantasyLeague,
) -> FantasyScoreCategoryBreakdown:
    """Calculate receiving fantasy points from league settings."""
    reception_points = (
        number(weekly_stat.receptions)
        * float(league_settings.reception_points)
    )
    receiving_yards_points = (
        number(weekly_stat.receiving_yards)
        / float(league_settings.receiving_yards_per_point)
    )
    receiving_td_points = (
        number(weekly_stat.receiving_tds)
        * float(league_settings.receiving_td_points)
    )

    return category(
        components={
            "receptions": reception_points,
            "receiving_yards": receiving_yards_points,
            "receiving_tds": receiving_td_points,
        }
    )


def calculate_kicking_points(
    weekly_stat: WeeklyFantasyStat,
) -> FantasyScoreCategoryBreakdown:
    """
    Calculate kicker points using existing Fantasy IQ loader behavior.

    FantasyLeague does not yet expose kicker-specific scoring settings, so
    this intentionally preserves the current common-scoring implementation.
    """
    made_0_19 = whole_number(weekly_stat.kicking_fg_made_0_19)
    made_20_29 = whole_number(weekly_stat.kicking_fg_made_20_29)
    made_30_39 = whole_number(weekly_stat.kicking_fg_made_30_39)
    made_40_49 = whole_number(weekly_stat.kicking_fg_made_40_49)
    made_50_59 = whole_number(weekly_stat.kicking_fg_made_50_59)
    made_60_plus = whole_number(weekly_stat.kicking_fg_made_60_plus)
    total_field_goals_made = whole_number(weekly_stat.kicking_fg_made)
    known_bucket_makes = (
        made_0_19
        + made_20_29
        + made_30_39
        + made_40_49
        + made_50_59
        + made_60_plus
    )
    unbucketed_under_40_makes = max(
        total_field_goals_made - known_bucket_makes,
        0,
    )
    missed_field_goals = whole_number(weekly_stat.kicking_fg_missed)
    made_extra_points = whole_number(weekly_stat.kicking_xp_made)
    missed_extra_points = whole_number(weekly_stat.kicking_xp_missed)

    return category(
        components={
            "fg_made_0_39": (
                made_0_19
                + made_20_29
                + made_30_39
                + unbucketed_under_40_makes
            )
            * 3,
            "fg_made_40_49": made_40_49 * 4,
            "fg_made_50_59": made_50_59 * 5,
            "fg_made_60_plus": made_60_plus * 6,
            "fg_missed": missed_field_goals * -1,
            "xp_made": made_extra_points,
            "xp_missed": missed_extra_points * -1,
        }
    )


def calculate_dst_points(
    weekly_stat: WeeklyFantasyStat,
) -> FantasyScoreCategoryBreakdown:
    """Return explicit unsupported DST status for native weekly scoring."""
    if is_dst_player(
        player_id=weekly_stat.player_id,
        position=weekly_stat.position,
    ):
        return FantasyScoreCategoryBreakdown(
            points=0.0,
            components={},
            supported=False,
            message=DST_UNSUPPORTED_MESSAGE,
        )

    return FantasyScoreCategoryBreakdown(
        points=0.0,
        components={},
        supported=True,
        message=None,
    )


def combine_player_week_scores(
    *,
    league: FantasyLeague,
    player_id: str,
    season: int,
    week: int,
    scores: Sequence[FantasyPlayerWeekScore],
) -> FantasyPlayerWeekScore:
    """Combine multiple same-week stat rows for one player."""
    breakdown = FantasyScoreBreakdown(
        passing=combine_categories(score.breakdown.passing for score in scores),
        rushing=combine_categories(score.breakdown.rushing for score in scores),
        receiving=combine_categories(
            score.breakdown.receiving for score in scores
        ),
        kicking=combine_categories(score.breakdown.kicking for score in scores),
        dst=combine_categories(score.breakdown.dst for score in scores),
    )
    total_points = round_score(
        breakdown.passing.points
        + breakdown.rushing.points
        + breakdown.receiving.points
        + breakdown.kicking.points
        + breakdown.dst.points
    )

    return FantasyPlayerWeekScore(
        league_id=league.id,
        player_id=player_id,
        season=season,
        week=week,
        total_points=total_points,
        stat_available=True,
        source_weekly_stat_ids=[
            stat_id
            for score in scores
            for stat_id in score.source_weekly_stat_ids
        ],
        stored_fantasy_points=sum_optional(
            score.stored_fantasy_points for score in scores
        ),
        stored_fantasy_points_ppr=sum_optional(
            score.stored_fantasy_points_ppr for score in scores
        ),
        breakdown=breakdown,
        warnings=dedupe(
            warning
            for score in scores
            for warning in score.warnings
        ),
    )


def combine_categories(
    categories: Iterable[FantasyScoreCategoryBreakdown],
) -> FantasyScoreCategoryBreakdown:
    """Sum category components while preserving unsupported status."""
    components: dict[str, float] = defaultdict(float)
    points = 0.0
    supported = True
    messages: list[str] = []

    for category_breakdown in categories:
        points += category_breakdown.points
        supported = supported and category_breakdown.supported

        if category_breakdown.message:
            messages.append(category_breakdown.message)

        for key, value in category_breakdown.components.items():
            components[key] += float(value)

    return FantasyScoreCategoryBreakdown(
        points=round_score(points),
        components={
            key: round_score(value)
            for key, value in sorted(components.items())
        },
        supported=supported,
        message=" ".join(dedupe(messages)) or None,
    )


def build_empty_score(
    *,
    league: FantasyLeague,
    player_id: str,
    season: int,
    week: int,
    stat_available: bool,
    warnings: list[str] | None = None,
) -> FantasyPlayerWeekScore:
    """Build a zero score when no source statistics are available."""
    return FantasyPlayerWeekScore(
        league_id=league.id,
        player_id=player_id,
        season=season,
        week=week,
        total_points=0.0,
        stat_available=stat_available,
        source_weekly_stat_ids=[],
        stored_fantasy_points=None,
        stored_fantasy_points_ppr=None,
        breakdown=FantasyScoreBreakdown(
            passing=empty_category(),
            rushing=empty_category(),
            receiving=empty_category(),
            kicking=empty_category(),
            dst=empty_category(),
        ),
        warnings=warnings or [],
    )


def validate_league_scoring_settings(
    league_settings: FantasyLeague,
) -> None:
    """Reject league scoring settings that cannot be calculated safely."""
    positive_fields = (
        "passing_yards_per_point",
        "rushing_yards_per_point",
        "receiving_yards_per_point",
    )

    invalid_fields = [
        field_name
        for field_name in positive_fields
        if float(getattr(league_settings, field_name, 0) or 0) <= 0
    ]

    if invalid_fields:
        raise ValueError(
            "League scoring settings must be greater than zero for: "
            + ", ".join(invalid_fields)
        )


def normalize_player_ids(
    player_ids: Iterable[str],
) -> list[str]:
    """Return unique, stripped player IDs while preserving input order."""
    normalized_ids: list[str] = []
    seen_ids: set[str] = set()

    for player_id in player_ids:
        normalized_id = str(player_id).strip()

        if not normalized_id or normalized_id in seen_ids:
            continue

        normalized_ids.append(normalized_id)
        seen_ids.add(normalized_id)

    return normalized_ids


def category(
    *,
    components: dict[str, float],
) -> FantasyScoreCategoryBreakdown:
    """Build a rounded supported category breakdown."""
    rounded_components = {
        key: round_score(value)
        for key, value in components.items()
        if round_score(value) != 0.0
    }

    return FantasyScoreCategoryBreakdown(
        points=round_score(sum(components.values())),
        components=rounded_components,
        supported=True,
        message=None,
    )


def empty_category() -> FantasyScoreCategoryBreakdown:
    """Return a supported zero-point category."""
    return FantasyScoreCategoryBreakdown(
        points=0.0,
        components={},
        supported=True,
        message=None,
    )


def source_stat_ids(
    weekly_stat: WeeklyFantasyStat,
) -> list[int]:
    """Return persisted weekly stat IDs when they are available."""
    if weekly_stat.weekly_stat_id is None:
        return []

    return [weekly_stat.weekly_stat_id]


def is_dst_player(
    *,
    player_id: str,
    position: str | None,
) -> bool:
    """Return whether a weekly row represents a fantasy team defense."""
    normalized_position = (position or "").strip().upper()

    return (
        normalized_position in {"DST", "DEF"}
        or player_id.strip().upper().startswith(TEAM_DEFENSE_PREFIX)
    )


def number(value) -> float:
    """Coerce nullable stat values to float."""
    return float(value or 0)


def whole_number(value) -> int:
    """Coerce nullable stat values to int."""
    return int(value or 0)


def round_score(value: float) -> float:
    """Apply Fantasy IQ's native weekly scoring precision."""
    return round(float(value or 0), ROUNDING_PLACES)


def optional_round(value) -> float | None:
    """Round a nullable stored comparison value."""
    if value is None:
        return None

    return round_score(value)


def sum_optional(values: Iterable[float | None]) -> float | None:
    """Sum nullable values, returning None only when all are missing."""
    present_values = [
        float(value)
        for value in values
        if value is not None
    ]

    if not present_values:
        return None

    return round_score(sum(present_values))


def dedupe(values: Iterable[str]) -> list[str]:
    """Deduplicate strings while preserving order."""
    results: list[str] = []
    seen: set[str] = set()

    for value in values:
        if value in seen:
            continue

        results.append(value)
        seen.add(value)

    return results
