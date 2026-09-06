"""Core calculations for the Fantasy IQ Draft Assistant."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    count_games,
    scoring_column,
    season_filters,
    sum_column,
)
from models.fantasy_team import FantasyTeam
from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.draft_assistant import (
    DraftBoardPlayer,
    DraftBoardResponse,
    DraftNextBestComparison,
    DraftRecommendationResponse,
    DraftRecommendationScoreBreakdown,
    DraftRecommendationTeamContext,
    DraftRecommendationType,
)
from schemas.draft_assistant import PositionNeed
from services.analytics_engine import (
    AnalyticsService,
    LeagueAnalyticsConfig,
    build_starter_requirements,
    build_starter_slots,
)
from services.bye_weeks import (
    build_team_bye_weeks,
)
from services.analytics_engine.constants import (
    DEFAULT_EXPECTED_GAMES,
    POSITION_OVERLOAD_PENALTIES,
    POSITION_OVERLOAD_THRESHOLDS,
    STARTER_REQUIREMENTS,
    SUPPORTED_FANTASY_POSITIONS,
)
from services.analytics_engine.positional_analysis import (
    PositionalPlayerValue,
    calculate_scarcity_bonuses as analytics_calculate_scarcity_bonuses,
)
from services.analytics_engine.team_metrics import (
    calculate_team_position_needs,
)
from services.player_projection_service import (
    PROJECTED_2026_POSITIONS,
    PlayerProjectionSnapshot,
    fetch_player_projection_map,
    is_2026_ppr_projection_context,
)


ROSTER_NEED_BONUS_SCALE = 3.0
MAX_ROSTER_CONSTRUCTION_PENALTY = 35.0
SPECIALIST_DEPTH_GATE_PENALTY = 140.0
SPECIALIST_DEPTH_MISSING_SLOT_PENALTY = 18.0
SINGLE_ROSTER_SPECIALIST_POSITIONS = {
    "DST",
    "K",
}
CORE_BACKUP_COVERAGE_GOALS = {
    "QB": 2,
    "RB": 4,
    "WR": 4,
    "TE": 2,
}

SUPPORTED_DRAFT_POSITIONS = SUPPORTED_FANTASY_POSITIONS


@dataclass(frozen=True)
class RosterContext:
    """Roster counts used to calculate position needs."""

    roster_counts: dict[str, int]
    starter_counts: dict[str, int]
    position_needs: list[PositionNeed]
    strongest_position: str | None = None
    weakest_position: str | None = None
    starter_completion: str = "0/8 starters filled"
    bench_depth_label: str = "Incomplete"
    open_starter_slots: int = 8
    open_starter_slot_names: tuple[str, ...] = ()
    estimated_team_points: float = 0.0


@dataclass(frozen=True)
class DraftCandidate:
    """Internal season aggregate before final board ranking."""

    player_id: str
    display_name: str
    headshot: str | None
    position: str
    team: str | None
    bye_week: int | None
    games_played: int
    fantasy_points_per_game: float
    attempts: int
    carries: int
    targets: int
    value_details: dict[str, float]
    projected_ppg: float | None = None
    projection_available: bool = False
    projection_source: str | None = None
    historical_ppg: float | None = None
    previous_season_ppg: float | None = None
    value_source: str = "historical"
    overall_rank: int | None = None
    tier: int | None = None
    position_rank: str | None = None
    adp: float | None = None
    adp_difference: float | None = None
    field_goals_made: int = 0
    field_goals_attempted: int = 0
    extra_points_made: int = 0
    extra_points_attempted: int = 0
    field_goals_made_40_49: int = 0
    field_goals_made_50_59: int = 0
    field_goals_made_60_plus: int = 0


def normalize_position(
    position: str | None,
) -> str:
    """Normalize fantasy-football position names."""
    normalized_position = (
        position or ""
    ).strip().upper()

    if normalized_position == "DEF":
        return "DST"

    return normalized_position


def calculate_base_draft_value(
    *,
    analytics_service: AnalyticsService,
    fantasy_points_per_game: float,
    replacement_level: float,
    games_played: int,
    position: str | None,
    attempts: int = 0,
    carries: int = 0,
    targets: int = 0,
    field_goals_made: int = 0,
    field_goals_attempted: int = 0,
    extra_points_made: int = 0,
    extra_points_attempted: int = 0,
    field_goals_made_40_49: int = 0,
    field_goals_made_50_59: int = 0,
    field_goals_made_60_plus: int = 0,
) -> dict[str, float]:
    """
    Calculate a player's value before roster needs or draft context.

    AnalyticsService is responsible for shared player value metrics. This
    adapter keeps the Draft Assistant response field named base_draft_value.
    """
    metrics = analytics_service.get_player_value_metrics(
        fantasy_points_per_game=fantasy_points_per_game,
        replacement_level=replacement_level,
        games_played=games_played,
        position=position,
        attempts=attempts,
        carries=carries,
        targets=targets,
        field_goals_made=field_goals_made,
        field_goals_attempted=(
            field_goals_attempted
        ),
        extra_points_made=extra_points_made,
        extra_points_attempted=(
            extra_points_attempted
        ),
        field_goals_made_40_49=(
            field_goals_made_40_49
        ),
        field_goals_made_50_59=(
            field_goals_made_50_59
        ),
        field_goals_made_60_plus=(
            field_goals_made_60_plus
        ),
    )

    return {
        **metrics,
        "base_draft_value": metrics[
            "player_value"
        ],
    }


def normalize_position_counts(
    counts: dict[str, int] | None,
) -> dict[str, int]:
    """Normalize nullable roster-count dictionaries."""
    normalized_counts: dict[str, int] = {}

    for position, count in (
        counts or {}
    ).items():
        normalized_position = (
            normalize_position(position)
        )

        if not normalized_position:
            continue

        normalized_counts[
            normalized_position
        ] = (
            normalized_counts.get(
                normalized_position,
                0,
            )
            + max(
                int(count),
                0,
            )
        )

    return normalized_counts


def calculate_position_needs(
    roster_counts: dict[str, int],
    starter_counts: dict[str, int] | None = None,
    open_starter_slots: list[str] | tuple[str, ...] | None = None,
    starter_requirements: dict[str, int] | None = None,
) -> list[PositionNeed]:
    """
    Calculate roster need by fantasy position.

    Deprecated Draft Assistant adapter: AnalyticsService/team metrics now
    owns position-need calculations. League-specific starter requirements
    can be supplied so this compatibility adapter remains league-aware.
    """
    normalized_roster_counts = (
        normalize_position_counts(
            roster_counts,
        )
    )

    effective_starter_requirements = (
        starter_requirements
        or STARTER_REQUIREMENTS
    )

    if starter_counts is None:
        normalized_starter_counts = {
            position: min(
                normalized_roster_counts.get(
                    position,
                    0,
                ),
                required_starters,
            )
            for position, required_starters
            in effective_starter_requirements.items()
        }
    else:
        normalized_starter_counts = (
            normalize_position_counts(
                starter_counts,
            )
        )

    inferred_open_starter_slots = (
        list(open_starter_slots)
        if open_starter_slots is not None
        else infer_open_starter_slots(
            normalized_starter_counts,
            starter_requirements=(
                effective_starter_requirements
            ),
        )
    )

    # Analytics Engine is responsible for shared roster construction needs.
    engine_need_scores = calculate_team_position_needs(
        position_counts=normalized_roster_counts,
        starter_counts=normalized_starter_counts,
        open_starter_slots=inferred_open_starter_slots,
        starter_requirements=(
            effective_starter_requirements
        ),
    )

    position_needs: list[
        PositionNeed
    ] = []

    for (
        position,
        required_starters,
    ) in effective_starter_requirements.items():
        current_total = (
            normalized_roster_counts.get(
                position,
                0,
            )
        )

        if starter_counts is None:
            current_starters = min(
                current_total,
                required_starters,
            )
        else:
            current_starters = min(
                normalized_starter_counts.get(
                    position,
                    0,
                ),
                required_starters,
            )

        open_starter_slot_count = max(
            required_starters
            - current_starters,
            0,
        )

        position_needs.append(
            PositionNeed(
                position=position,
                required_starters=(
                    required_starters
                ),
                current_starters=(
                    current_starters
                ),
                current_total=current_total,
                open_starter_slots=(
                    open_starter_slot_count
                ),
                need_score=(
                    engine_need_scores.get(
                        position,
                        0.0,
                    )
                ),
            )
        )

    return position_needs


def infer_open_starter_slots(
    starter_counts: dict[str, int],
    *,
    starter_requirements: dict[str, int] | None = None,
) -> list[str]:
    """Infer unfilled direct starter slots from starter counts."""
    effective_starter_requirements = (
        starter_requirements
        or STARTER_REQUIREMENTS
    )

    open_slots: list[str] = []

    for (
        position,
        required_starters,
    ) in effective_starter_requirements.items():
        current_starters = min(
            int(
                starter_counts.get(
                    position,
                    0,
                )
            ),
            required_starters,
        )

        for slot_index in range(
            current_starters + 1,
            required_starters + 1,
        ):
            open_slots.append(
                f"{position}-{slot_index}"
            )

    return open_slots


def position_need_lookup(
    position_needs: list[
        PositionNeed
    ],
) -> dict[str, float]:
    """Convert position-need models into a lookup dictionary."""
    return {
        item.position: float(
            item.need_score
        )
        for item in position_needs
    }


def get_position_need_score(
    *,
    position: str | None,
    need_lookup: dict[str, float],
) -> float:
    """Return a player's roster-need bonus by position."""
    normalized_position = (
        normalize_position(position)
    )

    return round(
        float(
            need_lookup.get(
                normalized_position,
                0.0,
            )
        )
        * ROSTER_NEED_BONUS_SCALE,
        2,
    )


def calculate_roster_construction_penalty(
    *,
    position: str | None,
    roster_counts: dict[str, int],
    position_needs: list[PositionNeed],
    draft_round: int,
    round_count: int,
) -> float:
    """
    Penalize bench-depth picks while important starter slots remain open.

    This keeps the recommendation from stacking a third, fourth, or fifth
    RB/WR before filling empty QB, RB, WR, or TE starter requirements.
    DST and K are only included once the core roster has enough backup
    coverage to handle normal starts and bye weeks.
    """
    normalized_position = normalize_position(position)
    needs_by_position = {
        need.position: need
        for need in position_needs
    }
    current_need = needs_by_position.get(
        normalized_position,
    )

    if current_need is None:
        return 0.0

    if current_need.open_starter_slots > 0:
        return 0.0

    positions_that_must_be_filled = {
        "QB",
        "RB",
        "WR",
        "TE",
    }

    if is_core_roster_coverage_ready(
        roster_counts=roster_counts,
        position_needs=position_needs,
    ):
        positions_that_must_be_filled.update(
            {
                "DST",
                "K",
            }
        )

    open_core_starter_slots = [
        need
        for need in position_needs
        if (
            need.position in positions_that_must_be_filled
            and need.position != normalized_position
            and need.open_starter_slots > 0
        )
    ]

    if not open_core_starter_slots:
        return 0.0

    penalty = 12.0

    if normalized_position in {
        "RB",
        "WR",
    }:
        penalty += 6.0

    excess_depth = max(
        current_need.current_total
        - current_need.required_starters,
        0,
    )

    penalty += excess_depth * 5.0

    return round(
        min(
            penalty,
            MAX_ROSTER_CONSTRUCTION_PENALTY,
        ),
        2,
    )


def calculate_specialist_depth_gate_penalty(
    *,
    position: str | None,
    roster_counts: dict[str, int],
    position_needs: list[PositionNeed],
) -> float:
    """Suppress DST/K until core backup and bye-week coverage is built."""
    normalized_position = normalize_position(position)

    if normalized_position not in {
        "DST",
        "K",
    }:
        return 0.0

    missing_core_slots = calculate_missing_core_coverage_slots(
        roster_counts=roster_counts,
        position_needs=position_needs,
    )

    if missing_core_slots <= 0:
        return 0.0

    return round(
        SPECIALIST_DEPTH_GATE_PENALTY
        + (
            missing_core_slots
            * SPECIALIST_DEPTH_MISSING_SLOT_PENALTY
        ),
        2,
    )


def is_core_roster_coverage_ready(
    *,
    roster_counts: dict[str, int],
    position_needs: list[PositionNeed],
) -> bool:
    """Return whether QB/RB/WR/TE depth can cover starts and byes."""
    return (
        calculate_missing_core_coverage_slots(
            roster_counts=roster_counts,
            position_needs=position_needs,
        )
        == 0
    )


def calculate_missing_core_coverage_slots(
    *,
    roster_counts: dict[str, int],
    position_needs: list[PositionNeed],
) -> int:
    """Count how many core backup slots are still needed before DST/K."""
    normalized_roster_counts = normalize_position_counts(
        roster_counts,
    )
    needs_by_position = {
        need.position: need
        for need in position_needs
    }
    missing_slots = 0

    for position, default_goal in (
        CORE_BACKUP_COVERAGE_GOALS.items()
    ):
        need = needs_by_position.get(position)

        if need is None:
            continue

        required_goal = max(
            default_goal,
            need.required_starters + 1,
        )
        current_total = (
            normalized_roster_counts.get(
                position,
                0,
            )
        )
        missing_slots += max(
            required_goal - current_total,
            0,
        )

    return missing_slots


def calculate_positional_overload_penalty(
    *,
    position: str | None,
    roster_counts: dict[str, int],
) -> float:
    """
    Penalize positions that are already heavily rostered.

    RB and WR allow greater depth because they fill multiple starter,
    FLEX, and bench roles. QB, TE, DST, and K receive earlier penalties.
    """
    normalized_position = (
        normalize_position(position)
    )

    normalized_roster_counts = (
        normalize_position_counts(
            roster_counts,
        )
    )

    current_total = (
        normalized_roster_counts.get(
            normalized_position,
            0,
        )
    )

    if normalized_position in {
        "DST",
        "K",
    } and current_total >= 1:
        return 250.0

    if normalized_position == "QB" and current_total >= 2:
        return 100.0

    if normalized_position == "TE" and current_total >= 2:
        return 40.0

    threshold = (
        POSITION_OVERLOAD_THRESHOLDS.get(
            normalized_position,
            3,
        )
    )

    projected_total = current_total + 1

    excess_players = max(
        projected_total - threshold,
        0,
    )

    penalty = (
        excess_players
        * POSITION_OVERLOAD_PENALTIES.get(
            normalized_position,
            2.0,
        )
    )

    return round(
        penalty,
        2,
    )


def candidate_allowed_by_roster_limits(
    *,
    candidate: DraftCandidate,
    roster_counts: dict[str, int],
) -> bool:
    """Return whether a candidate fits hard draft roster limits."""
    normalized_position = normalize_position(
        candidate.position,
    )

    if (
        normalized_position
        not in SINGLE_ROSTER_SPECIALIST_POSITIONS
    ):
        return True

    normalized_roster_counts = normalize_position_counts(
        roster_counts,
    )

    return (
        normalized_roster_counts.get(
            normalized_position,
            0,
        )
        < 1
    )


def filter_draft_candidates_for_roster_limits(
    *,
    candidates: list[DraftCandidate],
    roster_counts: dict[str, int],
) -> list[DraftCandidate]:
    """Remove players that would violate hard draft roster limits."""
    return [
        candidate
        for candidate in candidates
        if candidate_allowed_by_roster_limits(
            candidate=candidate,
            roster_counts=roster_counts,
        )
    ]


def resolve_draft_league_id(
    *,
    database: Session,
    team_id: int | None,
    league_id: int | None,
) -> int | None:
    """Resolve the league used for draft analytics without breaking legacy calls."""
    if league_id is not None:
        return int(league_id)

    if team_id is None:
        return None

    fantasy_team = database.get(
        FantasyTeam,
        team_id,
    )

    if fantasy_team is None:
        raise HTTPException(
            status_code=404,
            detail="Fantasy team not found.",
        )

    return int(
        fantasy_team.league_id
    )


def load_roster_context(
    *,
    database: Session,
    team_id: int | None,
    league_id: int | None = None,
    league_config: LeagueAnalyticsConfig | None = None,
    season: int = 2026,
    scoring_format: ScoringFormat = "ppr",
) -> RosterContext:
    """Load league-aware roster and starter context for an optional team."""
    analytics_service = AnalyticsService(
        database,
    )

    resolved_league_id = (
        None
        if league_config is not None
        else resolve_draft_league_id(
            database=database,
            team_id=team_id,
            league_id=league_id,
        )
    )

    zero_counts = {
        position: 0
        for position in SUPPORTED_DRAFT_POSITIONS
    }

    if league_config is not None:
        starter_requirements = build_starter_requirements(
            league_config,
        )
        starter_slots = list(
            build_starter_slots(
                league_config,
            )
        )
    elif resolved_league_id is not None:
        try:
            league_config = analytics_service.get_league_config(
                league_id=resolved_league_id,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=404,
                detail="Fantasy league not found.",
            ) from exc

        starter_requirements = build_starter_requirements(
            league_config,
        )
        starter_slots = list(
            build_starter_slots(
                league_config,
            )
        )
    else:
        # Legacy fallback for draft-board calls that predate league selection.
        starter_requirements = dict(
            STARTER_REQUIREMENTS
        )
        starter_slots = [
            "QB-1",
            "RB-1",
            "RB-2",
            "WR-1",
            "WR-2",
            "TE-1",
            "FLEX-1",
            "DST-1",
            "K-1",
        ]

    if team_id is None:
        position_needs = calculate_position_needs(
            zero_counts,
            zero_counts,
            open_starter_slots=starter_slots,
            starter_requirements=(
                starter_requirements
            ),
        )

        total_starter_slots = len(
            starter_slots
        )

        return RosterContext(
            roster_counts=zero_counts,
            starter_counts=zero_counts,
            position_needs=position_needs,
            strongest_position=None,
            weakest_position=None,
            starter_completion=(
                f"0/{total_starter_slots} starters filled"
            ),
            bench_depth_label="Incomplete",
            open_starter_slots=(
                total_starter_slots
            ),
            open_starter_slot_names=tuple(
                starter_slots
            ),
            estimated_team_points=0.0,
        )

    try:
        # AnalyticsService owns shared league-aware roster analytics.
        team_metrics = analytics_service.get_team_metrics(
            team_id=team_id,
            season=season,
            season_type="REG",
            scoring_format=scoring_format,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail="Fantasy team not found.",
        ) from exc

    roster_counts = normalize_position_counts(
        team_metrics.get(
            "position_counts",
            {},
        )
    )
    starter_counts = normalize_position_counts(
        team_metrics.get(
            "starter_counts",
            {},
        )
    )

    team_starter_slots = list(
        team_metrics.get(
            "starter_slots",
            starter_slots,
        )
    )

    open_starter_slot_names = list(
        team_metrics.get(
            "open_starter_slot_names",
            [],
        )
    )

    position_needs = calculate_position_needs(
        roster_counts,
        starter_counts,
        open_starter_slots=open_starter_slot_names,
        starter_requirements=(
            starter_requirements
        ),
    )

    starter_completion_data = team_metrics.get(
        "starter_completion",
        {},
    )
    filled_starter_slots = int(
        starter_completion_data.get(
            "filled_starter_slots",
            0,
        )
    )
    total_starter_slots = int(
        starter_completion_data.get(
            "total_starter_slots",
            len(team_starter_slots),
        )
    )

    return RosterContext(
        roster_counts=roster_counts,
        starter_counts=starter_counts,
        position_needs=position_needs,
        strongest_position=team_metrics.get(
            "strongest_position",
        ),
        weakest_position=team_metrics.get(
            "weakest_position",
        ),
        starter_completion=(
            f"{filled_starter_slots}/{total_starter_slots} starters filled"
        ),
        bench_depth_label=str(
            team_metrics.get(
                "bench_depth_label",
                "Incomplete",
            )
        ),
        open_starter_slots=int(
            starter_completion_data.get(
                "open_starter_slots",
                len(
                    team_metrics.get(
                        "open_starter_slot_names",
                        [],
                    )
                ),
            )
        ),
        open_starter_slot_names=tuple(
            open_starter_slot_names
        ),
        estimated_team_points=round(
            float(
                team_metrics.get(
                    "total_estimated_points",
                    0.0,
                )
            ),
            2,
        ),
    )


def build_draft_replacement_levels(
    *,
    database: Session,
    season: int,
    scoring_format: ScoringFormat,
    league_id: int | None = None,
) -> dict[str, float]:
    """Build league-aware draft replacement levels from the Analytics Engine."""
    analytics_service = AnalyticsService(
        database,
    )
    replacement_levels = analytics_service.get_replacement_levels(
        season=season,
        season_type="REG",
        scoring_format=scoring_format,
        league_id=league_id,
    )

    return {
        position: round(
            float(value),
            2,
        )
        for position, value
        in replacement_levels.items()
        if position in SUPPORTED_DRAFT_POSITIONS
    }


def fetch_draft_candidates(
    *,
    database: Session,
    analytics_service: AnalyticsService,
    season: int,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
    drafted_player_ids: set[str],
    position: str | None = None,
) -> list[DraftCandidate]:
    """Aggregate season player data for the draftable player pool."""
    if is_2026_ppr_projection_context(
        season=season,
        scoring_format=scoring_format,
    ):
        return fetch_2026_ppr_draft_candidates(
            database=database,
            analytics_service=analytics_service,
            scoring_format=scoring_format,
            replacement_levels=replacement_levels,
            drafted_player_ids=drafted_player_ids,
            position=position,
        )

    return fetch_historical_draft_candidates(
        database=database,
        analytics_service=analytics_service,
        season=season,
        scoring_format=scoring_format,
        replacement_levels=replacement_levels,
        drafted_player_ids=drafted_player_ids,
        position=position,
        value_source="historical",
    )


def fetch_historical_draft_candidates(
    *,
    database: Session,
    analytics_service: AnalyticsService,
    season: int,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
    drafted_player_ids: set[str],
    position: str | None = None,
    value_source: str = "historical",
    bye_week_season: int | None = None,
) -> list[DraftCandidate]:
    """Aggregate historical season player data for draft candidates."""
    points_column = scoring_column(
        scoring_format,
    )

    normalized_position = (
        normalize_position(position)
        if position
        else None
    )

    stat_position = case(
        (
            WeeklyFantasyStat.position == "DEF",
            "DST",
        ),
        else_=WeeklyFantasyStat.position,
    )

    filters = season_filters(
        season=season,
        season_type="REG",
    )

    filters.append(
        stat_position.in_(
            SUPPORTED_DRAFT_POSITIONS,
        )
    )

    if normalized_position:
        filters.append(
            stat_position == normalized_position,
        )

    if drafted_player_ids:
        filters.append(
            WeeklyFantasyStat.player_id.not_in(
                drafted_player_ids,
            )
        )

    statement = (
        select(
            WeeklyFantasyStat.player_id.label(
                "player_id",
            ),
            Player.display_name.label(
                "display_name",
            ),
            Player.headshot.label("headshot"),
            Player.latest_team.label("latest_team"),
            stat_position.label("position"),
            count_games().label("games_played"),
            sum_column(points_column).label(
                "total_fantasy_points",
            ),
            sum_column(WeeklyFantasyStat.attempts).label(
                "attempts",
            ),
            sum_column(WeeklyFantasyStat.carries).label(
                "carries",
            ),
            sum_column(WeeklyFantasyStat.targets).label(
                "targets",
            ),
            sum_column(WeeklyFantasyStat.kicking_fg_made).label(
                "field_goals_made",
            ),
            sum_column(WeeklyFantasyStat.kicking_fg_attempts).label(
                "field_goals_attempted",
            ),
            sum_column(WeeklyFantasyStat.kicking_xp_made).label(
                "extra_points_made",
            ),
            sum_column(WeeklyFantasyStat.kicking_xp_attempts).label(
                "extra_points_attempted",
            ),
            sum_column(WeeklyFantasyStat.kicking_fg_made_40_49).label(
                "field_goals_made_40_49",
            ),
            sum_column(WeeklyFantasyStat.kicking_fg_made_50_59).label(
                "field_goals_made_50_59",
            ),
            sum_column(WeeklyFantasyStat.kicking_fg_made_60_plus).label(
                "field_goals_made_60_plus",
            ),
        )
        .join(
            Player,
            Player.gsis_id
            == WeeklyFantasyStat.player_id,
        )
        .where(*filters)
        .group_by(
            WeeklyFantasyStat.player_id,
            Player.display_name,
            Player.headshot,
            Player.latest_team,
            stat_position,
        )
    )

    candidates: list[DraftCandidate] = []
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=(
            bye_week_season
            if bye_week_season is not None
            else season
        ),
    )

    for row in database.execute(statement).all():
        normalized_row_position = normalize_position(
            row.position,
        )

        if normalized_row_position not in SUPPORTED_DRAFT_POSITIONS:
            continue

        games_played = int(
            row.games_played or 0,
        )

        if games_played == 0:
            continue

        fantasy_points_per_game = (
            float(row.total_fantasy_points or 0)
            / games_played
        )

        value_details = calculate_base_draft_value(
            analytics_service=analytics_service,
            fantasy_points_per_game=(
                fantasy_points_per_game
            ),
            replacement_level=float(
                replacement_levels.get(
                    normalized_row_position,
                    0.0,
                )
            ),
            games_played=games_played,
            position=normalized_row_position,
            attempts=int(row.attempts or 0),
            carries=int(row.carries or 0),
            targets=int(row.targets or 0),
            field_goals_made=int(
                row.field_goals_made or 0
            ),
            field_goals_attempted=int(
                row.field_goals_attempted or 0
            ),
            extra_points_made=int(
                row.extra_points_made or 0
            ),
            extra_points_attempted=int(
                row.extra_points_attempted or 0
            ),
            field_goals_made_40_49=int(
                row.field_goals_made_40_49 or 0
            ),
            field_goals_made_50_59=int(
                row.field_goals_made_50_59 or 0
            ),
            field_goals_made_60_plus=int(
                row.field_goals_made_60_plus or 0
            ),
        )

        candidates.append(
            DraftCandidate(
                player_id=row.player_id,
                display_name=row.display_name,
                headshot=row.headshot,
                position=normalized_row_position,
                team=row.latest_team,
                bye_week=bye_weeks.get(
                    row.latest_team or "",
                ),
                games_played=games_played,
                fantasy_points_per_game=round(
                    fantasy_points_per_game,
                    2,
                ),
                attempts=int(row.attempts or 0),
                carries=int(row.carries or 0),
                targets=int(row.targets or 0),
                value_details=value_details,
                historical_ppg=round(
                    fantasy_points_per_game,
                    2,
                ),
                value_source=value_source,
                field_goals_made=int(
                    row.field_goals_made or 0
                ),
                field_goals_attempted=int(
                    row.field_goals_attempted or 0
                ),
                extra_points_made=int(
                    row.extra_points_made or 0
                ),
                extra_points_attempted=int(
                    row.extra_points_attempted or 0
                ),
                field_goals_made_40_49=int(
                    row.field_goals_made_40_49 or 0
                ),
                field_goals_made_50_59=int(
                    row.field_goals_made_50_59 or 0
                ),
                field_goals_made_60_plus=int(
                    row.field_goals_made_60_plus
                    or 0
                ),
            )
        )

    if (
        normalized_position in {
            None,
            "DST",
        }
    ):
        candidates.extend(
            build_synthetic_team_defense_candidates(
                database=database,
                analytics_service=analytics_service,
                season=season,
                scoring_format=scoring_format,
                replacement_levels=replacement_levels,
                drafted_player_ids=drafted_player_ids,
                existing_player_ids={
                    candidate.player_id
                    for candidate in candidates
                },
                value_source=value_source,
            )
        )

    return candidates


def fetch_2026_ppr_draft_candidates(
    *,
    database: Session,
    analytics_service: AnalyticsService,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
    drafted_player_ids: set[str],
    position: str | None = None,
) -> list[DraftCandidate]:
    """Build 2026 PPR candidates from projections with explicit fallbacks."""
    normalized_position = (
        normalize_position(position)
        if position
        else None
    )

    projection_positions = (
        {normalized_position}
        if normalized_position
        in PROJECTED_2026_POSITIONS
        else PROJECTED_2026_POSITIONS
        if normalized_position is None
        else set()
    )

    projections = (
        fetch_player_projection_map(
            database=database,
            season=2026,
            scoring_format=scoring_format,
            positions=projection_positions,
        )
        if projection_positions
        else {}
    )

    projected_player_ids = {
        player_id
        for player_id, projection
        in projections.items()
        if (
            projection.projection_available
            and player_id
            not in drafted_player_ids
        )
    }

    player_lookup = fetch_player_details_map(
        database=database,
        player_ids=projected_player_ids,
    )

    historical_candidates = (
        fetch_historical_draft_candidates(
            database=database,
            analytics_service=analytics_service,
            season=2025,
            scoring_format=scoring_format,
            replacement_levels=replacement_levels,
            drafted_player_ids=drafted_player_ids,
            position=position,
            value_source="historical_fallback",
            bye_week_season=2026,
        )
    )

    historical_lookup = {
        candidate.player_id: candidate
        for candidate in historical_candidates
    }

    candidates: list[DraftCandidate] = []
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=2026,
    )

    for player_id in projected_player_ids:
        projection = projections[player_id]
        player = player_lookup.get(
            player_id
        )

        if player is None:
            continue

        position_from_projection = normalize_position(
            projection.position
            or player.position
        )

        if (
            position_from_projection
            not in PROJECTED_2026_POSITIONS
            or position_from_projection
            not in replacement_levels
        ):
            continue

        previous_candidate = (
            historical_lookup.get(
                player_id
            )
        )
        projected_ppg = float(
            projection.projected_ppg
            or 0.0
        )

        value_details = calculate_base_draft_value(
            analytics_service=analytics_service,
            fantasy_points_per_game=projected_ppg,
            replacement_level=float(
                replacement_levels[
                    position_from_projection
                ]
            ),
            games_played=DEFAULT_EXPECTED_GAMES,
            position=position_from_projection,
            attempts=(
                previous_candidate.attempts
                if previous_candidate
                else 0
            ),
            carries=(
                previous_candidate.carries
                if previous_candidate
                else 0
            ),
            targets=(
                previous_candidate.targets
                if previous_candidate
                else 0
            ),
        )

        candidates.append(
            DraftCandidate(
                player_id=player.gsis_id,
                display_name=player.display_name,
                headshot=player.headshot,
                position=position_from_projection,
                team=player.latest_team,
                bye_week=bye_weeks.get(
                    player.latest_team or "",
                ),
                games_played=(
                    previous_candidate.games_played
                    if previous_candidate
                    else 0
                ),
                fantasy_points_per_game=round(
                    projected_ppg,
                    2,
                ),
                attempts=(
                    previous_candidate.attempts
                    if previous_candidate
                    else 0
                ),
                carries=(
                    previous_candidate.carries
                    if previous_candidate
                    else 0
                ),
                targets=(
                    previous_candidate.targets
                    if previous_candidate
                    else 0
                ),
                value_details=value_details,
                projected_ppg=round(
                    projected_ppg,
                    2,
                ),
                projection_available=True,
                projection_source=projection.source,
                historical_ppg=resolve_historical_ppg(
                    projection=projection,
                    historical_candidate=(
                        previous_candidate
                    ),
                ),
                previous_season_ppg=(
                    projection.previous_season_ppg
                ),
                value_source="2026_projection",
                overall_rank=projection.overall_rank,
                tier=projection.tier,
                position_rank=projection.position_rank,
                adp=projection.adp,
                adp_difference=(
                    projection.adp_difference
                ),
            )
        )

    projected_candidate_ids = {
        candidate.player_id
        for candidate in candidates
    }

    for candidate in historical_candidates:
        if candidate.player_id in projected_candidate_ids:
            continue

        if candidate.position == "DST" and (
            "DST" not in replacement_levels
        ):
            continue

        if (
            candidate.position
            not in replacement_levels
        ):
            continue

        if (
            normalized_position is not None
            and candidate.position
            != normalized_position
        ):
            continue

        candidates.append(
            enrich_historical_fallback_candidate(
                candidate=candidate,
                projection=projections.get(
                    candidate.player_id
                ),
            )
        )

    return candidates


def fetch_player_details_map(
    *,
    database: Session,
    player_ids: set[str],
) -> dict[str, Player]:
    """Batch-load player rows for projected candidates."""
    if not player_ids:
        return {}

    return {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(
                Player.gsis_id.in_(
                    player_ids
                )
            )
        ).all()
    }


def resolve_historical_ppg(
    *,
    projection: PlayerProjectionSnapshot,
    historical_candidate: DraftCandidate | None,
) -> float | None:
    """Return prior-season context without relabeling it as projection."""
    if projection.previous_season_ppg is not None:
        return round(
            float(
                projection.previous_season_ppg
            ),
            2,
        )

    if historical_candidate is not None:
        return historical_candidate.historical_ppg

    return None


def enrich_historical_fallback_candidate(
    *,
    candidate: DraftCandidate,
    projection: PlayerProjectionSnapshot | None,
) -> DraftCandidate:
    """Attach missing-projection metadata to a fallback candidate."""
    return replace(
        candidate,
        projected_ppg=(
            round(
                float(
                    projection.projected_ppg
                ),
                2,
            )
            if projection
            and projection.projected_ppg is not None
            else None
        ),
        projection_available=False,
        projection_source=(
            projection.source
            if projection
            else None
        ),
        previous_season_ppg=(
            projection.previous_season_ppg
            if projection
            else candidate.previous_season_ppg
        ),
        historical_ppg=(
            resolve_historical_ppg(
                projection=projection,
                historical_candidate=candidate,
            )
            if projection
            else candidate.historical_ppg
        ),
        value_source="historical_fallback",
        overall_rank=(
            projection.overall_rank
            if projection
            else candidate.overall_rank
        ),
        tier=(
            projection.tier
            if projection
            else candidate.tier
        ),
        position_rank=(
            projection.position_rank
            if projection
            else candidate.position_rank
        ),
        adp=(
            projection.adp
            if projection
            else candidate.adp
        ),
        adp_difference=(
            projection.adp_difference
            if projection
            else candidate.adp_difference
        ),
    )


def build_synthetic_team_defense_candidates(
    *,
    database: Session,
    analytics_service: AnalyticsService,
    season: int,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
    drafted_player_ids: set[str],
    existing_player_ids: set[str],
    value_source: str = "historical",
) -> list[DraftCandidate]:
    """
    Build draftable team-defense rows when DST is synthetic.

    The current historical dataset does not persist weekly DST fantasy
    stat rows for every NFL team. These candidates make defenses draftable
    without inventing projection data.
    """
    candidates: list[DraftCandidate] = []
    season_stat_count = (
        database.scalar(
            select(func.count()).select_from(
                WeeklyFantasyStat
            ).where(
                *season_filters(
                    season=season,
                    season_type="REG",
                )
            )
        )
        or 0
    )

    if season_stat_count == 0:
        return candidates

    defense_strength_lookup = (
        build_team_defense_strength_lookup(
            database=database,
            season=season,
            scoring_format=scoring_format,
        )
    )

    teams = database.scalars(
        select(Team).order_by(Team.team_abbr)
    ).all()
    bye_weeks = build_team_bye_weeks(
        database=database,
        season=season,
    )

    for team in teams:
        player_id = f"TEAM-DEF-{team.team_abbr}"

        if (
            player_id in drafted_player_ids
            or player_id in existing_player_ids
        ):
            continue

        value_details = calculate_base_draft_value(
            analytics_service=analytics_service,
            fantasy_points_per_game=float(
                defense_strength_lookup.get(
                    team.team_abbr,
                    0.0,
                )
            ),
            replacement_level=float(
                replacement_levels.get(
                    "DST",
                    0.0,
                )
            ),
            games_played=1,
            position="DST",
        )

        candidates.append(
            DraftCandidate(
                player_id=player_id,
                display_name=(
                    f"{team.team_name} Defense"
                ),
                headshot=(
                    team.team_logo_espn
                    or team.team_logo_squared
                ),
                position="DST",
                team=team.team_abbr,
                bye_week=bye_weeks.get(
                    team.team_abbr,
                ),
                games_played=1,
                fantasy_points_per_game=float(
                    defense_strength_lookup.get(
                        team.team_abbr,
                        0.0,
                    )
                ),
                attempts=0,
                carries=0,
                targets=0,
                value_details=value_details,
                historical_ppg=float(
                    defense_strength_lookup.get(
                        team.team_abbr,
                        0.0,
                    )
                ),
                value_source=value_source,
            )
        )

    return candidates


def build_team_defense_strength_lookup(
    *,
    database: Session,
    season: int,
    scoring_format: ScoringFormat,
) -> dict[str, float]:
    """
    Estimate DST strength from historical opponent fantasy production.

    Lower opponent fantasy points allowed by a team defense receives a
    higher draft-board estimate. This is historical-season context, not a
    future projection.
    """
    points_column = scoring_column(
        scoring_format,
    )
    statement = (
        select(
            WeeklyFantasyStat.opponent_team.label(
                "defense_team",
            ),
            WeeklyFantasyStat.game_id.label(
                "game_id",
            ),
            func.coalesce(
                func.sum(points_column),
                0,
            ).label("points_allowed"),
        )
        .where(
            *season_filters(
                season=season,
                season_type="REG",
            ),
            WeeklyFantasyStat.opponent_team.is_not(
                None
            ),
        )
        .group_by(
            WeeklyFantasyStat.opponent_team,
            WeeklyFantasyStat.game_id,
        )
    )

    allowed_points_by_team: defaultdict[
        str,
        list[float],
    ] = defaultdict(list)

    for row in database.execute(statement).all():
        team_abbr = (
            row.defense_team or ""
        ).strip().upper()

        if not team_abbr:
            continue

        allowed_points_by_team[team_abbr].append(
            max(
                float(row.points_allowed or 0.0),
                0.0,
            )
        )

    team_allowed_averages = {
        team_abbr: (
            sum(values)
            / len(values)
        )
        for team_abbr, values in allowed_points_by_team.items()
        if values
    }

    if not team_allowed_averages:
        return {}

    league_average_allowed = (
        sum(team_allowed_averages.values())
        / len(team_allowed_averages)
    )

    return {
        team_abbr: round(
            max(
                0.0,
                7.0
                + (
                    league_average_allowed
                    - average_allowed
                )
                / 10.0,
            ),
            2,
        )
        for team_abbr, average_allowed in team_allowed_averages.items()
    }


def calculate_positional_scarcity_bonuses(
    candidates: list[DraftCandidate],
) -> dict[str, float]:
    """
    Calculate scarcity from the remaining player pool.

    Analytics Engine owns positional scarcity; this adapter converts Draft
    Assistant candidates into the engine's positional-player value shape.
    """
    player_values = [
        PositionalPlayerValue(
            player_id=candidate.player_id,
            position=candidate.position,
            games_played=candidate.games_played,
            total_fantasy_points=round(
                candidate.fantasy_points_per_game
                * candidate.games_played,
                2,
            ),
            fantasy_points_per_game=(
                candidate.fantasy_points_per_game
            ),
        )
        for candidate in candidates
    ]

    return analytics_calculate_scarcity_bonuses(
        player_values,
    )


def calculate_round_strategy_adjustment(
    *,
    position: str | None,
    draft_round: int,
    round_count: int,
    base_draft_value: float,
) -> float:
    """Adjust draft value based on position and draft round."""
    normalized_position = normalize_position(
        position,
    )
    safe_round = max(
        int(draft_round),
        1,
    )
    safe_base_value = max(
        float(base_draft_value),
        0.0,
    )
    if normalized_position in {
        "RB",
        "WR",
    }:
        return 0.0

    if normalized_position == "QB":
        if safe_round <= 1:
            return -10.0 if safe_base_value >= 80 else -18.0

        if safe_round <= 2:
            return -6.0 if safe_base_value >= 80 else -12.0

        if safe_round <= 4:
            return -4.0

        if safe_round >= 10:
            return 2.0

        return 0.0

    if normalized_position == "TE":
        if safe_base_value >= 65:
            return 0.0

        if safe_round <= 2:
            return -7.0

        if safe_round <= 5:
            return -4.0

        if safe_round >= 11:
            return 1.5

        return 0.0

    if normalized_position == "DST":
        return 0.0

    if normalized_position == "K":
        return 0.0

    return 0.0


def parse_position_rank_number(
    position_rank: str | None,
) -> int | None:
    """Extract the numeric rank from values like QB12 or RB3."""
    if not position_rank:
        return None

    digits = "".join(
        character
        for character in position_rank
        if character.isdigit()
    )

    if not digits:
        return None

    return int(digits)


def calculate_projection_market_adjustment(
    candidate: DraftCandidate,
) -> float:
    """
    Penalize weak projected draft profiles.

    The 2026 upload carries projected PPG, positional rank, and ADP. Draft
    ranking should not let a low-projection late-market QB jump better QBs
    simply because shared historical workload metrics gave him a small floor.
    """
    if (
        candidate.value_source == "historical_fallback"
        and candidate.position in PROJECTED_2026_POSITIONS
    ):
        return -8.0

    if candidate.value_source != "2026_projection":
        return 0.0

    value_over_replacement = float(
        candidate.value_details.get(
            "value_over_replacement",
            0.0,
        )
    )
    adjustment = 0.0

    if value_over_replacement < 0:
        adjustment -= min(
            abs(value_over_replacement) * 2.0,
            12.0,
        )

    position_rank = parse_position_rank_number(
        candidate.position_rank,
    )
    position_thresholds = {
        "QB": 18,
        "RB": 48,
        "WR": 60,
        "TE": 18,
    }
    rank_threshold = position_thresholds.get(
        candidate.position,
    )

    if (
        position_rank is not None
        and rank_threshold is not None
        and position_rank > rank_threshold
    ):
        adjustment -= min(
            (position_rank - rank_threshold)
            * 0.45,
            8.0,
        )

    if candidate.adp is not None:
        adjustment += max(
            min(
                (120.0 - float(candidate.adp))
                / 80.0,
                2.0,
            ),
            -3.0,
        )

    return round(
        adjustment,
        2,
    )


def calculate_starter_deadline_adjustment(
    *,
    position: str | None,
    position_needs: list[PositionNeed],
    draft_round: int,
    round_count: int,
    open_starter_slot_names: tuple[str, ...] | list[str] | None = None,
) -> float:
    """Force late drafts to fill starters before running out of rounds."""
    normalized_position = normalize_position(
        position,
    )
    remaining_user_picks = max(
        int(round_count) - int(draft_round) + 1,
        1,
    )
    open_slot_names = tuple(
        open_starter_slot_names or ()
    )
    open_starter_count = (
        len(open_slot_names)
        if open_slot_names
        else sum(
            max(
                need.open_starter_slots,
                0,
            )
            for need in position_needs
        )
    )

    if open_starter_count <= 0:
        return 0.0

    fills_open_starter = (
        candidate_fills_open_starter(
            position=normalized_position,
            position_needs=position_needs,
            open_starter_slot_names=open_slot_names,
        )
    )

    if fills_open_starter:
        if open_starter_count >= remaining_user_picks:
            return 70.0

        if open_starter_count >= remaining_user_picks - 1:
            return 45.0

        if open_starter_count >= remaining_user_picks - 2:
            return 25.0

        return 8.0

    if open_starter_count >= remaining_user_picks:
        return -160.0

    if open_starter_count >= remaining_user_picks - 1:
        return -90.0

    if open_starter_count >= remaining_user_picks - 2:
        return -45.0

    if int(draft_round) >= max(
        int(round_count) - 3,
        1,
    ):
        return -15.0

    return 0.0


def candidate_fills_open_starter(
    *,
    position: str,
    position_needs: list[PositionNeed],
    open_starter_slot_names: tuple[str, ...],
) -> bool:
    """Return whether a position can fill any currently open starter slot."""
    for need in position_needs:
        if (
            need.position == position
            and need.open_starter_slots > 0
        ):
            return True

    normalized_slots = {
        slot.upper()
        for slot in open_starter_slot_names
    }

    if any(
        slot.startswith("FLEX-")
        for slot in normalized_slots
    ):
        if position in {
            "RB",
            "WR",
            "TE",
        }:
            return True

    if any(
        slot.startswith("SUPERFLEX-")
        for slot in normalized_slots
    ):
        if position in {
            "QB",
            "RB",
            "WR",
            "TE",
        }:
            return True

    return False


def build_draft_board_response(
    *,
    database: Session,
    season: int,
    scoring_format: ScoringFormat,
    drafted_player_ids: list[str] | None = None,
    team_id: int | None = None,
    league_id: int | None = None,
    draft_round: int = 1,
    round_count: int = 16,
    position: str | None = None,
    limit: int = 100,
) -> DraftBoardResponse:
    """Build a ranked draft board from stored season statistics."""
    analytics_service = AnalyticsService(
        database,
    )

    normalized_drafted_player_ids = {
        player_id.strip()
        for player_id in (
            drafted_player_ids or []
        )
        if player_id.strip()
    }

    resolved_league_id = resolve_draft_league_id(
        database=database,
        team_id=team_id,
        league_id=league_id,
    )

    roster_context = load_roster_context(
        database=database,
        team_id=team_id,
        league_id=resolved_league_id,
        season=season,
        scoring_format=scoring_format,
    )

    replacement_levels = build_draft_replacement_levels(
        database=database,
        season=season,
        scoring_format=scoring_format,
        league_id=resolved_league_id,
    )

    all_remaining_candidates = fetch_draft_candidates(
        database=database,
        analytics_service=analytics_service,
        season=season,
        scoring_format=scoring_format,
        replacement_levels=replacement_levels,
        drafted_player_ids=normalized_drafted_player_ids,
    )
    all_remaining_candidates = (
        filter_draft_candidates_for_roster_limits(
            candidates=all_remaining_candidates,
            roster_counts=roster_context.roster_counts,
        )
    )

    scarcity_bonuses = calculate_positional_scarcity_bonuses(
        all_remaining_candidates,
    )

    normalized_filter_position = (
        normalize_position(position)
        if position
        else None
    )

    filtered_candidates = [
        candidate
        for candidate in all_remaining_candidates
        if (
            normalized_filter_position is None
            or candidate.position
            == normalized_filter_position
        )
    ]

    need_lookup = position_need_lookup(
        roster_context.position_needs,
    )

    players = [
        build_draft_board_player(
            candidate=candidate,
            roster_counts=roster_context.roster_counts,
            position_needs=roster_context.position_needs,
            need_lookup=need_lookup,
            scarcity_bonus=scarcity_bonuses.get(
                candidate.player_id,
                0.0,
            ),
            draft_round=draft_round,
            round_count=round_count,
            open_starter_slot_names=(
                roster_context
                .open_starter_slot_names
            ),
        )
        for candidate in filtered_candidates
    ]

    players.sort(
        key=lambda player: (
            -player.draft_score,
            -player.base_draft_value,
            -player.fantasy_points_per_game,
            player.adp
            if player.adp is not None
            else float("inf"),
            parse_position_rank_number(
                player.position_rank
            )
            if player.position_rank is not None
            else 9999,
            player.display_name,
            player.player_id,
        )
    )

    ranked_players = [
        player.model_copy(
            update={
                "rank": rank,
            }
        )
        for rank, player in enumerate(
            players[:limit],
            start=1,
        )
    ]

    return DraftBoardResponse(
        season=season,
        scoring_format=scoring_format,
        total_players=len(players),
        replacement_levels=replacement_levels,
        players=ranked_players,
    )


def build_draft_board_player(
    *,
    candidate: DraftCandidate,
    roster_counts: dict[str, int],
    position_needs: list[PositionNeed],
    need_lookup: dict[str, float],
    scarcity_bonus: float,
    draft_round: int,
    round_count: int = 16,
    open_starter_slot_names: tuple[str, ...] | list[str] | None = None,
) -> DraftBoardPlayer:
    """Convert one draft candidate into a ranked board player."""
    base_draft_value = candidate.value_details[
        "base_draft_value"
    ]
    roster_need_bonus = get_position_need_score(
        position=candidate.position,
        need_lookup=need_lookup,
    )
    positional_overload_penalty = (
        calculate_positional_overload_penalty(
            position=candidate.position,
            roster_counts=roster_counts,
        )
        + calculate_specialist_depth_gate_penalty(
            position=candidate.position,
            roster_counts=roster_counts,
            position_needs=position_needs,
        )
        + calculate_roster_construction_penalty(
            position=candidate.position,
            roster_counts=roster_counts,
            position_needs=position_needs,
            draft_round=draft_round,
            round_count=round_count,
        )
    )
    round_strategy_adjustment = (
        calculate_round_strategy_adjustment(
            position=candidate.position,
            draft_round=draft_round,
            round_count=round_count,
            base_draft_value=base_draft_value,
        )
        + calculate_projection_market_adjustment(
            candidate,
        )
        + calculate_starter_deadline_adjustment(
            position=candidate.position,
            position_needs=position_needs,
            draft_round=draft_round,
            round_count=round_count,
            open_starter_slot_names=(
                open_starter_slot_names
            ),
        )
    )

    draft_score = round(
        max(
            base_draft_value
            + roster_need_bonus
            + scarcity_bonus
            + round_strategy_adjustment
            - positional_overload_penalty,
            0.0,
        ),
        2,
    )

    return DraftBoardPlayer(
        rank=1,
        player_id=candidate.player_id,
        display_name=candidate.display_name,
        headshot=candidate.headshot,
        position=candidate.position,
        team=candidate.team,
        bye_week=candidate.bye_week,
        games_played=candidate.games_played,
        fantasy_points_per_game=(
            candidate.value_details[
                "fantasy_points_per_game"
            ]
        ),
        replacement_level=candidate.value_details[
            "replacement_level"
        ],
        value_over_replacement=(
            candidate.value_details[
                "value_over_replacement"
            ]
        ),
        reliability_multiplier=(
            candidate.value_details[
                "reliability_multiplier"
            ]
        ),
        workload_bonus=candidate.value_details[
            "workload_bonus"
        ],
        elite_player_premium=(
            candidate.value_details[
                "elite_player_premium"
            ]
        ),
        base_draft_value=base_draft_value,
        roster_need_bonus=roster_need_bonus,
        positional_scarcity_bonus=scarcity_bonus,
        positional_overload_penalty=(
            positional_overload_penalty
        ),
        round_strategy_adjustment=(
            round_strategy_adjustment
        ),
        draft_score=draft_score,
        projected_ppg=candidate.projected_ppg,
        projection_available=(
            candidate.projection_available
        ),
        projection_source=candidate.projection_source,
        historical_ppg=candidate.historical_ppg,
        previous_season_ppg=(
            candidate.previous_season_ppg
        ),
        value_source=candidate.value_source,
        overall_rank=candidate.overall_rank,
        tier=candidate.tier,
        position_rank=candidate.position_rank,
        adp=candidate.adp,
        adp_difference=candidate.adp_difference,
        explanation=build_player_explanation(
            candidate=candidate,
            roster_need_bonus=roster_need_bonus,
            scarcity_bonus=scarcity_bonus,
            positional_overload_penalty=(
                positional_overload_penalty
            ),
            round_strategy_adjustment=(
                round_strategy_adjustment
            ),
            draft_score=draft_score,
        ),
    )


def build_player_explanation(
    *,
    candidate: DraftCandidate,
    roster_need_bonus: float,
    scarcity_bonus: float,
    positional_overload_penalty: float,
    round_strategy_adjustment: float,
    draft_score: float,
) -> str:
    """Build a deterministic player-level draft explanation."""
    value_details = candidate.value_details

    explanation_parts = [
        (
            f"{candidate.display_name} has a base draft value of "
            f"{value_details['base_draft_value']:.2f} from "
            f"{value_details['fantasy_points_per_game']:.2f} "
            f"{describe_value_source(candidate.value_source)}."
        ),
        (
            f"That is {value_details['value_over_replacement']:.2f} "
            "points per game over replacement at "
            f"{candidate.position}."
        ),
        (
            f"Roster need adds {roster_need_bonus:.2f}; "
            f"remaining-pool scarcity adds {scarcity_bonus:.2f}."
        ),
    ]

    if positional_overload_penalty > 0:
        if candidate.position in {
            "DST",
            "K",
        }:
            explanation_parts.append(
                "Core roster coverage is not ready for a specialist yet, "
                f"creating a {positional_overload_penalty:.2f} penalty."
            )
        else:
            explanation_parts.append(
                "Current roster depth creates a "
                f"{positional_overload_penalty:.2f} overload penalty."
            )
    else:
        explanation_parts.append(
            "There is no positional overload penalty."
        )

    if round_strategy_adjustment != 0:
        explanation_parts.append(
            "Draft context adjustment is "
            f"{round_strategy_adjustment:+.2f}."
        )
    else:
        explanation_parts.append(
            "Draft context adjustment is 0.00."
        )

    explanation_parts.append(
        f"Final draft score is {draft_score:.2f}."
    )

    return " ".join(explanation_parts)


def describe_value_source(
    value_source: str,
) -> str:
    if value_source == "2026_projection":
        return "projected fantasy points per game"

    if value_source == "historical_fallback":
        return "historical fallback fantasy points per game"

    return "fantasy points per game"


def build_score_breakdown(
    player: DraftBoardPlayer,
) -> DraftRecommendationScoreBreakdown:
    """Return score components using the existing draft-score formula."""
    return DraftRecommendationScoreBreakdown(
        player_value=player.base_draft_value,
        roster_need_bonus=player.roster_need_bonus,
        positional_scarcity_bonus=(
            player.positional_scarcity_bonus
        ),
        round_strategy_adjustment=(
            player.round_strategy_adjustment
        ),
        positional_overload_penalty=(
            player.positional_overload_penalty
        ),
        final_draft_score=player.draft_score,
    )


def get_biggest_need(
    position_needs: list[PositionNeed],
) -> str | None:
    """Return the position with the highest current need score."""
    meaningful_needs = [
        need
        for need in position_needs
        if need.need_score > 0
    ]

    if not meaningful_needs:
        return None

    return max(
        meaningful_needs,
        key=lambda need: (
            need.need_score,
            need.open_starter_slots,
            need.position,
        ),
    ).position


def get_position_need(
    position_needs: list[PositionNeed],
    position: str | None,
) -> PositionNeed | None:
    """Return current need details for one position."""
    normalized_position = normalize_position(
        position,
    )

    for need in position_needs:
        if need.position == normalized_position:
            return need

    return None


def build_team_context(
    roster_context: RosterContext,
) -> DraftRecommendationTeamContext:
    """Build user-facing team context for the recommendation card."""
    return DraftRecommendationTeamContext(
        roster_counts=roster_context.roster_counts,
        strongest_position=roster_context.strongest_position,
        weakest_position=roster_context.weakest_position,
        biggest_need=get_biggest_need(
            roster_context.position_needs,
        ),
        starter_completion=(
            roster_context.starter_completion
        ),
        bench_depth_label=(
            roster_context.bench_depth_label
        ),
        open_starter_slots=(
            roster_context.open_starter_slots
        ),
        estimated_team_points=(
            roster_context.estimated_team_points
        ),
    )


RECOMMENDATION_TYPE_LABELS = {
    "BEST_OVERALL_VALUE": "Best Overall Value",
    "BIGGEST_TEAM_NEED": "Biggest Team Need",
    "POSITIONAL_SCARCITY": "Positional Scarcity",
    "SAFE_VALUE": "Safe Value",
    "BALANCED_PICK": "Balanced Pick",
}


def determine_recommendation_type(
    *,
    recommended_player: DraftBoardPlayer,
    board_players: list[DraftBoardPlayer],
    roster_context: RosterContext,
) -> DraftRecommendationType:
    """Classify why the recommended player won using transparent rules."""
    biggest_need = get_biggest_need(
        roster_context.position_needs,
    )
    max_player_value = max(
        (
            player.base_draft_value
            for player in board_players
        ),
        default=recommended_player.base_draft_value,
    )
    contextual_adjustment = (
        recommended_player.roster_need_bonus
        + recommended_player.positional_scarcity_bonus
        + recommended_player.round_strategy_adjustment
        - recommended_player.positional_overload_penalty
    )
    largest_contextual_bonus = max(
        recommended_player.roster_need_bonus,
        recommended_player.positional_scarcity_bonus,
        abs(
            min(
                recommended_player.round_strategy_adjustment,
                0.0,
            )
        ),
        recommended_player.positional_overload_penalty,
    )

    if (
        biggest_need == recommended_player.position
        and recommended_player.roster_need_bonus >= 10
        and recommended_player.roster_need_bonus
        >= recommended_player.positional_scarcity_bonus
        and recommended_player.roster_need_bonus
        >= recommended_player.positional_overload_penalty
    ):
        code = "BIGGEST_TEAM_NEED"
    elif (
        recommended_player.positional_scarcity_bonus >= 3
        and recommended_player.positional_scarcity_bonus
        >= max(
            recommended_player.roster_need_bonus,
            recommended_player.positional_overload_penalty,
        )
    ):
        code = "POSITIONAL_SCARCITY"
    elif (
        recommended_player.base_draft_value
        >= max_player_value - 1
        and abs(contextual_adjustment) <= 5
    ):
        code = "BEST_OVERALL_VALUE"
    elif (
        recommended_player.base_draft_value >= 50
        and recommended_player.positional_overload_penalty == 0
        and recommended_player.round_strategy_adjustment >= -2
    ):
        code = "SAFE_VALUE"
    elif largest_contextual_bonus == 0:
        code = "BEST_OVERALL_VALUE"
    else:
        code = "BALANCED_PICK"

    return DraftRecommendationType(
        code=code,
        label=RECOMMENDATION_TYPE_LABELS[code],
    )


def build_reason_points(
    *,
    recommended_player: DraftBoardPlayer,
    alternative: DraftBoardPlayer | None,
    board_players: list[DraftBoardPlayer],
    roster_context: RosterContext,
) -> list[str]:
    """Build deterministic, supported reason points."""
    reason_points: list[str] = []
    biggest_need = get_biggest_need(
        roster_context.position_needs,
    )
    recommended_need = get_position_need(
        roster_context.position_needs,
        recommended_player.position,
    )
    max_value_over_replacement = max(
        (
            player.value_over_replacement
            for player in board_players
        ),
        default=recommended_player.value_over_replacement,
    )
    max_player_value = max(
        (
            player.base_draft_value
            for player in board_players
        ),
        default=recommended_player.base_draft_value,
    )

    if (
        biggest_need == recommended_player.position
        and biggest_need is not None
    ):
        reason_points.append(
            f"{format_position_name(biggest_need)} is currently your biggest roster need."
        )

    if (
        recommended_need is not None
        and recommended_need.open_starter_slots > 0
    ):
        reason_points.append(
            "This pick fills an open starter slot."
        )

    if (
        recommended_player.base_draft_value
        >= max_player_value - 0.01
    ):
        reason_points.append(
            "This player has the highest raw player value among available options."
        )

    if (
        recommended_player.value_over_replacement
        >= max_value_over_replacement - 0.01
    ):
        reason_points.append(
            "This player has the highest value over replacement among available options."
        )

    if recommended_player.positional_scarcity_bonus >= 3:
        reason_points.append(
            f"The remaining {format_position_name(recommended_player.position).lower()} tier drops after this player."
        )

    if (
        alternative is not None
        and alternative.positional_overload_penalty
        > recommended_player.positional_overload_penalty
        and alternative.positional_overload_penalty > 0
    ):
        reason_points.append(
            f"Another {format_position_name(alternative.position).lower()} would receive an overload penalty."
        )

    if recommended_player.round_strategy_adjustment < 0:
        reason_points.append(
            f"{format_position_name(recommended_player.position)} receives an early-round strategy penalty in this format."
        )
    elif recommended_player.round_strategy_adjustment >= 20:
        reason_points.append(
            "Draft context prioritizes filling starters before rounds run out."
        )

    if (
        alternative is not None
        and recommended_player.draft_score
        > alternative.draft_score
    ):
        reason_points.append(
            "This player improves your draft score more than the next-best option."
        )

    if not reason_points:
        reason_points.append(
            "This recommendation wins through a balanced mix of player value and roster fit."
        )

    if len(reason_points) == 1:
        if (
            recommended_player.value_source
            == "2026_projection"
        ):
            reason_points.append(
                "Estimated points use the uploaded 2026 PPR projection."
            )
        elif (
            recommended_player.value_source
            == "historical_fallback"
        ):
            reason_points.append(
                "Estimated points use a labeled historical fallback because no usable 2026 projection is available."
            )
        else:
            reason_points.append(
                "Estimated points based on selected historical-season production."
            )

    return reason_points[:5]


def build_next_best_comparison(
    *,
    recommended_player: DraftBoardPlayer,
    alternative: DraftBoardPlayer | None,
) -> DraftNextBestComparison:
    """Compare the recommendation with the true second-ranked player."""
    if alternative is None:
        return DraftNextBestComparison(
            recommended_player_name=(
                recommended_player.display_name
            ),
            alternative_player_name=None,
            recommended_player_value=(
                recommended_player.base_draft_value
            ),
            alternative_player_value=None,
            recommended_roster_need_bonus=(
                recommended_player.roster_need_bonus
            ),
            alternative_roster_need_bonus=None,
            recommended_scarcity_bonus=(
                recommended_player.positional_scarcity_bonus
            ),
            alternative_scarcity_bonus=None,
            recommended_overload_penalty=(
                recommended_player.positional_overload_penalty
            ),
            alternative_overload_penalty=None,
            recommended_final_score=(
                recommended_player.draft_score
            ),
            alternative_final_score=None,
            explanation=(
                "No other eligible player is available for comparison."
            ),
        )

    score_gap = round(
        recommended_player.draft_score
        - alternative.draft_score,
        2,
    )
    value_gap = round(
        recommended_player.base_draft_value
        - alternative.base_draft_value,
        2,
    )
    need_gap = round(
        recommended_player.roster_need_bonus
        - alternative.roster_need_bonus,
        2,
    )
    scarcity_gap = round(
        recommended_player.positional_scarcity_bonus
        - alternative.positional_scarcity_bonus,
        2,
    )
    overload_gap = round(
        alternative.positional_overload_penalty
        - recommended_player.positional_overload_penalty,
        2,
    )

    explanation_reasons: list[str] = []

    if value_gap > 0:
        explanation_reasons.append(
            f"{recommended_player.display_name} has {value_gap:.2f} more player value"
        )

    if need_gap > 0:
        explanation_reasons.append(
            f"{need_gap:.2f} more roster-need bonus"
        )

    if scarcity_gap > 0:
        explanation_reasons.append(
            f"{scarcity_gap:.2f} more scarcity bonus"
        )

    if overload_gap > 0:
        explanation_reasons.append(
            f"{overload_gap:.2f} less overload penalty"
        )

    if not explanation_reasons:
        explanation_reasons.append(
            "the tiebreakers favored the recommended player"
        )

    explanation = (
        f"{recommended_player.display_name} finished {score_gap:.2f} draft-score points ahead of "
        f"{alternative.display_name} because "
        f"{', '.join(explanation_reasons)}."
    )

    return DraftNextBestComparison(
        recommended_player_name=(
            recommended_player.display_name
        ),
        alternative_player_name=(
            alternative.display_name
        ),
        recommended_player_value=(
            recommended_player.base_draft_value
        ),
        alternative_player_value=(
            alternative.base_draft_value
        ),
        recommended_roster_need_bonus=(
            recommended_player.roster_need_bonus
        ),
        alternative_roster_need_bonus=(
            alternative.roster_need_bonus
        ),
        recommended_scarcity_bonus=(
            recommended_player.positional_scarcity_bonus
        ),
        alternative_scarcity_bonus=(
            alternative.positional_scarcity_bonus
        ),
        recommended_overload_penalty=(
            recommended_player.positional_overload_penalty
        ),
        alternative_overload_penalty=(
            alternative.positional_overload_penalty
        ),
        recommended_final_score=(
            recommended_player.draft_score
        ),
        alternative_final_score=(
            alternative.draft_score
        ),
        explanation=explanation,
    )


def format_position_name(
    position: str | None,
) -> str:
    """Return readable position text for deterministic explanations."""
    normalized_position = normalize_position(
        position,
    )
    names = {
        "QB": "Quarterback",
        "RB": "Running back",
        "WR": "Wide receiver",
        "TE": "Tight end",
        "DST": "Defense",
        "K": "Kicker",
    }

    return names.get(
        normalized_position,
        "This position",
    )


def build_draft_recommendation_response(
    *,
    board: DraftBoardResponse,
    roster_context: RosterContext,
    draft_round: int,
    pick: int,
) -> DraftRecommendationResponse:
    """Build the recommendation response from a ranked board."""
    recommended_player = board.players[0]
    alternatives = board.players[1:6]
    next_best_alternative = (
        alternatives[0]
        if alternatives
        else None
    )
    score_breakdown = build_score_breakdown(
        recommended_player,
    )
    team_context = build_team_context(
        roster_context,
    )
    recommendation_type = determine_recommendation_type(
        recommended_player=recommended_player,
        board_players=board.players,
        roster_context=roster_context,
    )
    reason_points = build_reason_points(
        recommended_player=recommended_player,
        alternative=next_best_alternative,
        board_players=board.players,
        roster_context=roster_context,
    )
    next_best_comparison = build_next_best_comparison(
        recommended_player=recommended_player,
        alternative=next_best_alternative,
    )

    reason = (
        f"{recommended_player.display_name} ranks first because "
        f"a {recommended_player.base_draft_value:.2f} base draft value, "
        f"{recommended_player.roster_need_bonus:.2f} roster-need bonus, "
        f"{recommended_player.positional_scarcity_bonus:.2f} scarcity bonus, "
        f"and {recommended_player.round_strategy_adjustment:+.2f} round "
        "adjustment produce the highest final score after subtracting "
        f"{recommended_player.positional_overload_penalty:.2f} for overload."
    )

    return DraftRecommendationResponse(
        season=board.season,
        scoring_format=board.scoring_format,
        round=draft_round,
        pick=pick,
        recommended_player=recommended_player,
        final_recommended_player=recommended_player,
        recommendation_source="algorithm",
        alternatives=alternatives,
        best_available=board.players[:20],
        position_needs=roster_context.position_needs,
        roster_counts=roster_context.roster_counts,
        replacement_levels=board.replacement_levels,
        score_breakdown=score_breakdown,
        team_context=team_context,
        recommendation_type=recommendation_type,
        reason_points=reason_points,
        next_best_comparison=next_best_comparison,
        reason=reason,
    )
