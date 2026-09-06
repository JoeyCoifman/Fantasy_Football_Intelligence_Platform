"""Reusable fantasy-team analytics for Fantasy IQ."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    build_player_season_summary,
)
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from services.analytics_engine.constants import (
    POSITION_PRIORITY_WEIGHTS,
    SUPPORTED_FANTASY_POSITIONS,
)
from services.analytics_engine.league_config import (
    LeagueAnalyticsConfig,
    build_starter_requirements,
    get_league_analytics_config,
)
from services.analytics_engine.player_metrics import (
    build_player_value_metrics,
    normalize_position,
)
from services.analytics_engine.positional_analysis import (
    build_replacement_levels,
)


POSITION_STRENGTH_BASELINE = 50.0
POSITION_STRENGTH_VOR_SCALE = 5.0

# ---------------------------------------------------------------------------
# BACKWARDS-COMPATIBILITY DEFAULTS
# ---------------------------------------------------------------------------
#
# These represent the original Fantasy IQ standard roster configuration.
#
# New league-aware analytics should use:
#
#     build_starter_slots(league_config)
#     build_bench_slots(league_config)
#
# These constants remain available so older feature services can continue
# importing them while they are migrated to league-specific roster settings.

DEFAULT_STARTER_SLOTS: tuple[str, ...] = (
    "QB-1",
    "RB-1",
    "RB-2",
    "WR-1",
    "WR-2",
    "TE-1",
    "FLEX-1",
    "DST-1",
    "K-1",
)

DEFAULT_BENCH_SLOTS: tuple[str, ...] = (
    "BENCH-1",
    "BENCH-2",
    "BENCH-3",
    "BENCH-4",
    "BENCH-5",
    "BENCH-6",
    "BENCH-7",
)


@dataclass(frozen=True)
class TeamRosterEntry:
    """Normalized roster information used by the Analytics Engine."""

    roster_player_id: int
    player_id: str
    display_name: str
    position: str
    latest_team: str | None
    headshot: str | None
    roster_slot: str
    is_starter: bool


# ---------------------------------------------------------------------------
# ROSTER SLOT HELPERS
# ---------------------------------------------------------------------------

def normalize_roster_slot(
    roster_slot: str | None,
) -> str:
    """Normalize a fantasy roster slot."""
    return (
        roster_slot or ""
    ).strip().upper()


def is_bench_slot(
    roster_slot: str | None,
) -> bool:
    """Return whether a roster slot is a bench position."""
    return normalize_roster_slot(
        roster_slot,
    ).startswith("BENCH-")


def roster_slot_label(
    roster_slot: str | None,
) -> str:
    """Return the clean display label for a roster slot."""
    normalized_slot = normalize_roster_slot(
        roster_slot,
    )

    if not normalized_slot:
        return "UNKNOWN"

    return normalized_slot.split(
        "-",
        maxsplit=1,
    )[0]


def build_starter_slots(
    config: LeagueAnalyticsConfig,
) -> tuple[str, ...]:
    """
    Build starter-slot names dynamically from league configuration.

    Example:
    QB-1
    RB-1
    RB-2
    WR-1
    WR-2
    TE-1
    FLEX-1
    DST-1
    """

    slots: list[str] = []

    def add_slots(
        prefix: str,
        count: int,
    ) -> None:
        for index in range(
            1,
            max(int(count), 0) + 1,
        ):
            slots.append(
                f"{prefix}-{index}"
            )

    add_slots(
        "QB",
        config.qb_slots,
    )

    add_slots(
        "RB",
        config.rb_slots,
    )

    add_slots(
        "WR",
        config.wr_slots,
    )

    add_slots(
        "TE",
        config.te_slots,
    )

    add_slots(
        "FLEX",
        config.flex_slots,
    )

    add_slots(
        "SUPERFLEX",
        config.superflex_slots,
    )

    add_slots(
        "DST",
        config.dst_slots,
    )

    add_slots(
        "K",
        config.k_slots,
    )

    return tuple(
        slots
    )


def build_bench_slots(
    config: LeagueAnalyticsConfig,
) -> tuple[str, ...]:
    """Build bench-slot names dynamically from league configuration."""

    return tuple(
        f"BENCH-{index}"
        for index in range(
            1,
            config.bench_slots + 1,
        )
    )


def is_starter_slot(
    roster_slot: str | None,
    *,
    starter_slots: Iterable[str] | None = None,
) -> bool:
    """
    Return whether a roster slot belongs to the starting lineup.

    If starter_slots is omitted, common starter prefixes are used for
    backwards compatibility.
    """
    normalized_slot = normalize_roster_slot(
        roster_slot,
    )

    if starter_slots is not None:
        normalized_starter_slots = {
            normalize_roster_slot(
                slot,
            )
            for slot in starter_slots
        }

        return (
            normalized_slot
            in normalized_starter_slots
        )

    return (
        normalized_slot.startswith("QB-")
        or normalized_slot.startswith("RB-")
        or normalized_slot.startswith("WR-")
        or normalized_slot.startswith("TE-")
        or normalized_slot.startswith("FLEX-")
        or normalized_slot.startswith("SUPERFLEX-")
        or normalized_slot.startswith("DST-")
        or normalized_slot.startswith("K-")
    )


# ---------------------------------------------------------------------------
# POSITION COUNTS
# ---------------------------------------------------------------------------

def empty_position_counts() -> dict[str, int]:
    """Return a zero-filled fantasy-position count dictionary."""
    return {
        position: 0
        for position
        in SUPPORTED_FANTASY_POSITIONS
    }


def normalize_position_counts(
    counts: dict[str, int] | None,
) -> dict[str, int]:
    """Normalize and zero-fill positional count dictionaries."""
    normalized_counts = (
        empty_position_counts()
    )

    for position, count in (
        counts or {}
    ).items():
        normalized_position = (
            normalize_position(
                position,
            )
        )

        if (
            normalized_position
            not in normalized_counts
        ):
            continue

        normalized_counts[
            normalized_position
        ] += max(
            int(count),
            0,
        )

    return normalized_counts


def calculate_position_counts(
    roster_entries: Iterable[
        TeamRosterEntry
    ],
) -> dict[str, int]:
    """Count every rostered player by fantasy position."""

    counts = empty_position_counts()

    for entry in roster_entries:
        position = normalize_position(
            entry.position,
        )

        if position in counts:
            counts[
                position
            ] += 1

    return counts


def calculate_starter_position_counts(
    roster_entries: Iterable[
        TeamRosterEntry
    ],
) -> dict[str, int]:
    """Count starting players by their actual fantasy position."""

    counts = empty_position_counts()

    for entry in roster_entries:
        if not entry.is_starter:
            continue

        position = normalize_position(
            entry.position,
        )

        if position in counts:
            counts[
                position
            ] += 1

    return counts


# ---------------------------------------------------------------------------
# STARTER COMPLETION
# ---------------------------------------------------------------------------

def calculate_open_starter_slots(
    roster_entries: Iterable[
        TeamRosterEntry
    ],
    *,
    starter_slots: Iterable[str],
) -> list[str]:
    """Return league-specific starter slots that are not occupied."""

    occupied_slots = {
        normalize_roster_slot(
            entry.roster_slot,
        )
        for entry
        in roster_entries
        if entry.is_starter
    }

    normalized_starter_slots = [
        normalize_roster_slot(
            roster_slot,
        )
        for roster_slot
        in starter_slots
    ]

    return [
        roster_slot
        for roster_slot
        in normalized_starter_slots
        if roster_slot
        not in occupied_slots
    ]


def calculate_starter_completion(
    roster_entries: Iterable[
        TeamRosterEntry
    ],
    *,
    starter_slots: Iterable[str],
) -> dict[str, float | int]:
    """Calculate league-specific starting-lineup completion."""

    roster_entries_list = list(
        roster_entries,
    )

    normalized_starter_slots = [
        normalize_roster_slot(
            slot,
        )
        for slot
        in starter_slots
    ]

    total_starter_slots = len(
        normalized_starter_slots
    )

    occupied_starter_slots = {
        normalize_roster_slot(
            entry.roster_slot,
        )
        for entry
        in roster_entries_list
        if (
            entry.is_starter
            and normalize_roster_slot(
                entry.roster_slot,
            )
            in normalized_starter_slots
        )
    }

    filled_starter_slots = min(
        len(
            occupied_starter_slots
        ),
        total_starter_slots,
    )

    open_starter_slots = max(
        total_starter_slots
        - filled_starter_slots,
        0,
    )

    completion_percentage = round(
        (
            filled_starter_slots
            / total_starter_slots
            * 100
        )
        if total_starter_slots
        else 0.0,
        2,
    )

    return {
        "filled_starter_slots": (
            filled_starter_slots
        ),
        "total_starter_slots": (
            total_starter_slots
        ),
        "open_starter_slots": (
            open_starter_slots
        ),
        "completion_percentage": (
            completion_percentage
        ),
    }


# ---------------------------------------------------------------------------
# TEAM POSITION NEEDS
# ---------------------------------------------------------------------------

def calculate_team_position_needs(
    *,
    position_counts: dict[str, int],
    starter_counts: dict[str, int],
    open_starter_slots: Iterable[str],
    starter_requirements: dict[str, int] | None = None,
) -> dict[str, float]:
    """
    Calculate general team need by position.

    These scores are shared team analytics. Draft-specific round and
    scarcity adjustments belong in the Draft Assistant.
    """

    normalized_position_counts = (
        normalize_position_counts(
            position_counts,
        )
    )

    normalized_starter_counts = (
        normalize_position_counts(
            starter_counts,
        )
    )

    open_slots = {
        normalize_roster_slot(
            roster_slot,
        )
        for roster_slot
        in open_starter_slots
    }

    effective_starter_requirements = (
        starter_requirements
        or {
            "QB": 1,
            "RB": 2,
            "WR": 2,
            "TE": 1,
            "DST": 1,
        }
    )

    flex_is_open = any(
        slot.startswith("FLEX-")
        for slot in open_slots
    )

    superflex_is_open = any(
        slot.startswith("SUPERFLEX-")
        for slot in open_slots
    )

    position_needs: dict[
        str,
        float,
    ] = {}

    for (
        position,
        required_starters,
    ) in (
        effective_starter_requirements.items()
    ):
        current_total = (
            normalized_position_counts.get(
                position,
                0,
            )
        )

        current_starters = (
            normalized_starter_counts.get(
                position,
                0,
            )
        )

        missing_starters = max(
            required_starters
            - current_starters,
            0,
        )

        if (
            required_starters == 0
        ):
            raw_need = 0.0

        elif (
            missing_starters
            == required_starters
        ):
            raw_need = 10.0

        elif (
            missing_starters > 0
        ):
            raw_need = 6.0

        elif (
            current_total
            == required_starters
        ):
            raw_need = 2.0

        else:
            raw_need = 0.0

        if (
            flex_is_open
            and position
            in {
                "RB",
                "WR",
                "TE",
            }
        ):
            raw_need += 2.0

        if (
            superflex_is_open
            and position
            in {
                "QB",
                "RB",
                "WR",
                "TE",
            }
        ):
            if position == "QB":
                raw_need += 4.0
            else:
                raw_need += 1.0

        priority_weight = (
            POSITION_PRIORITY_WEIGHTS.get(
                position,
                1.0,
            )
        )

        position_needs[
            position
        ] = round(
            raw_need
            * priority_weight,
            2,
        )

    return position_needs


# ---------------------------------------------------------------------------
# POSITION STRENGTH
# ---------------------------------------------------------------------------

def calculate_position_strength_score(
    value_over_replacement_values: list[
        float
    ],
) -> float:
    """
    Convert average value over replacement into a 0-100 score.

    A replacement-level positional group receives approximately 50.
    Positive VOR raises the score and negative VOR lowers it.
    """

    if not value_over_replacement_values:
        return 0.0

    average_vor = (
        sum(
            value_over_replacement_values
        )
        / len(
            value_over_replacement_values
        )
    )

    strength_score = (
        POSITION_STRENGTH_BASELINE
        + average_vor
        * POSITION_STRENGTH_VOR_SCALE
    )

    return round(
        min(
            max(
                strength_score,
                0.0,
            ),
            100.0,
        ),
        2,
    )


def calculate_position_strengths(
    player_metrics: Iterable[
        dict[str, Any]
    ],
) -> dict[str, float]:
    """Calculate roster strength for every supported fantasy position."""

    values_by_position: defaultdict[
        str,
        list[float],
    ] = defaultdict(
        list
    )

    for metrics in player_metrics:
        position = normalize_position(
            metrics.get(
                "position",
            )
        )

        if (
            position
            not in SUPPORTED_FANTASY_POSITIONS
        ):
            continue

        values_by_position[
            position
        ].append(
            float(
                metrics.get(
                    "value_over_replacement",
                    0.0,
                )
            )
        )

    return {
        position: (
            calculate_position_strength_score(
                values_by_position.get(
                    position,
                    [],
                )
            )
        )
        for position
        in SUPPORTED_FANTASY_POSITIONS
    }


def determine_strongest_position(
    position_strengths: dict[
        str,
        float,
    ],
) -> str | None:
    """Return the strongest nonempty fantasy position."""

    nonempty_strengths = {
        position: score
        for position, score
        in position_strengths.items()
        if score > 0
    }

    if not nonempty_strengths:
        return None

    return max(
        nonempty_strengths,
        key=nonempty_strengths.get,
    )


def determine_weakest_position(
    *,
    position_strengths: dict[
        str,
        float,
    ],
    position_needs: dict[
        str,
        float,
    ],
) -> str | None:
    """
    Return the roster's weakest position.

    Unfilled positions with meaningful need are prioritized over weak but
    already filled positions.
    """

    if position_needs:
        highest_need = max(
            position_needs.values(),
        )

        if highest_need > 0:
            return max(
                position_needs,
                key=position_needs.get,
            )

    nonempty_strengths = {
        position: score
        for position, score
        in position_strengths.items()
        if score > 0
    }

    if not nonempty_strengths:
        return None

    return min(
        nonempty_strengths,
        key=nonempty_strengths.get,
    )


# ---------------------------------------------------------------------------
# ROSTER BALANCE / BENCH DEPTH
# ---------------------------------------------------------------------------

def calculate_roster_balance_score(
    position_strengths: dict[
        str,
        float,
    ],
) -> float:
    """
    Calculate how evenly strength is distributed across filled positions.

    A more balanced roster receives a higher score.
    """

    active_scores = [
        float(score)
        for score
        in position_strengths.values()
        if score > 0
    ]

    if not active_scores:
        return 0.0

    if len(active_scores) == 1:
        return 25.0

    average_score = (
        sum(
            active_scores
        )
        / len(
            active_scores
        )
    )

    average_deviation = (
        sum(
            abs(
                score
                - average_score
            )
            for score
            in active_scores
        )
        / len(
            active_scores
        )
    )

    balance_score = (
        100.0
        - average_deviation
        * 2.0
    )

    return round(
        min(
            max(
                balance_score,
                0.0,
            ),
            100.0,
        ),
        2,
    )


def calculate_bench_depth_score(
    bench_player_metrics: Iterable[
        dict[str, Any]
    ],
) -> float:
    """Calculate bench quality from average player value."""

    bench_values = [
        max(
            float(
                metrics.get(
                    "player_value",
                    0.0,
                )
            ),
            0.0,
        )
        for metrics
        in bench_player_metrics
    ]

    if not bench_values:
        return 0.0

    average_bench_value = (
        sum(
            bench_values
        )
        / len(
            bench_values
        )
    )

    return round(
        min(
            average_bench_value,
            100.0,
        ),
        2,
    )


def classify_score(
    score: float,
) -> str:
    """Convert a numerical team score into a readable classification."""

    safe_score = max(
        float(score),
        0.0,
    )

    if safe_score >= 85:
        return "Excellent"

    if safe_score >= 70:
        return "Strong"

    if safe_score >= 55:
        return "Average"

    if safe_score >= 35:
        return "Weak"

    return "Incomplete"


# ---------------------------------------------------------------------------
# COMPLETE TEAM ANALYTICS
# ---------------------------------------------------------------------------

def build_team_metrics(
    *,
    database: Session,
    team_id: int,
    season: int,
    season_type: str | None = "REG",
    scoring_format: ScoringFormat = "ppr",
) -> dict[str, Any]:
    """
    Build complete database-backed fantasy-team analytics.

    This is the primary reusable team-metrics function for the platform.
    """

    fantasy_team = database.get(
        FantasyTeam,
        team_id,
    )

    if fantasy_team is None:
        raise ValueError(
            f"Fantasy team {team_id} was not found."
        )

    league_config = (
        get_league_analytics_config(
            database=database,
            league_id=(
                fantasy_team.league_id
            ),
        )
    )

    starter_requirements = (
        build_starter_requirements(
            league_config,
        )
    )

    starter_slots = (
        build_starter_slots(
            league_config,
        )
    )

    bench_slots = (
        build_bench_slots(
            league_config,
        )
    )

    statement = (
        select(
            FantasyRosterPlayer,
            Player,
        )
        .join(
            Player,
            Player.gsis_id
            == FantasyRosterPlayer.player_id,
        )
        .where(
            FantasyRosterPlayer.fantasy_team_id
            == team_id
        )
        .order_by(
            FantasyRosterPlayer.is_starter.desc(),
            FantasyRosterPlayer.roster_slot,
        )
    )

    rows = database.execute(
        statement,
    ).all()

    roster_entries: list[
        TeamRosterEntry
    ] = []

    for (
        roster_player,
        player,
    ) in rows:
        roster_entries.append(
            TeamRosterEntry(
                roster_player_id=(
                    roster_player.id
                ),
                player_id=(
                    player.gsis_id
                ),
                display_name=(
                    player.display_name
                ),
                position=(
                    normalize_position(
                        player.position,
                    )
                ),
                latest_team=(
                    player.latest_team
                ),
                headshot=(
                    player.headshot
                ),
                roster_slot=(
                    normalize_roster_slot(
                        roster_player.roster_slot
                    )
                ),
                is_starter=bool(
                    roster_player.is_starter
                ),
            )
        )

    replacement_levels = (
        build_replacement_levels(
            database=database,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
            league_config=(
                league_config
            ),
        )
    )

    all_player_metrics: list[
        dict[str, Any]
    ] = []

    starter_player_metrics: list[
        dict[str, Any]
    ] = []

    bench_player_metrics: list[
        dict[str, Any]
    ] = []

    for entry in roster_entries:
        player = database.get(
            Player,
            entry.player_id,
        )

        if player is None:
            continue

        season_summary = (
            build_player_season_summary(
                database=database,
                player=player,
                season=season,
                season_type=season_type,
                scoring_format=scoring_format,
            )
        )

        position = (
            normalize_position(
                season_summary.get(
                    "position",
                )
            )
        )

        metrics = (
            build_player_value_metrics(
                fantasy_points_per_game=float(
                    season_summary.get(
                        "fantasy_points_per_game",
                        0.0,
                    )
                ),
                replacement_level=float(
                    replacement_levels.get(
                        position,
                        0.0,
                    )
                ),
                games_played=int(
                    season_summary.get(
                        "games_played",
                        0,
                    )
                ),
                position=position,
                attempts=int(
                    season_summary.get(
                        "attempts",
                        0,
                    )
                ),
                carries=int(
                    season_summary.get(
                        "carries",
                        0,
                    )
                ),
                targets=int(
                    season_summary.get(
                        "targets",
                        0,
                    )
                ),
            )
        )

        player_result: dict[
            str,
            Any,
        ] = {
            "roster_player_id": (
                entry.roster_player_id
            ),
            "player_id": (
                entry.player_id
            ),
            "display_name": (
                entry.display_name
            ),
            "position": (
                position
            ),
            "latest_team": (
                entry.latest_team
            ),
            "headshot": (
                entry.headshot
            ),
            "roster_slot": (
                entry.roster_slot
            ),
            "is_starter": (
                entry.is_starter
            ),
            **metrics,
        }

        all_player_metrics.append(
            player_result,
        )

        if entry.is_starter:
            starter_player_metrics.append(
                player_result,
            )
        else:
            bench_player_metrics.append(
                player_result,
            )

    position_counts = (
        calculate_position_counts(
            roster_entries,
        )
    )

    starter_counts = (
        calculate_starter_position_counts(
            roster_entries,
        )
    )

    open_starter_slots = (
        calculate_open_starter_slots(
            roster_entries,
            starter_slots=(
                starter_slots
            ),
        )
    )

    starter_completion = (
        calculate_starter_completion(
            roster_entries,
            starter_slots=(
                starter_slots
            ),
        )
    )

    position_needs = (
        calculate_team_position_needs(
            position_counts=(
                position_counts
            ),
            starter_counts=(
                starter_counts
            ),
            open_starter_slots=(
                open_starter_slots
            ),
            starter_requirements=(
                starter_requirements
            ),
        )
    )

    position_strengths = (
        calculate_position_strengths(
            all_player_metrics,
        )
    )

    strongest_position = (
        determine_strongest_position(
            position_strengths,
        )
    )

    weakest_position = (
        determine_weakest_position(
            position_strengths=(
                position_strengths
            ),
            position_needs=(
                position_needs
            ),
        )
    )

    starter_estimated_points = round(
        sum(
            float(
                player.get(
                    "estimated_season_points",
                    0.0,
                )
            )
            for player
            in starter_player_metrics
        ),
        2,
    )

    bench_estimated_points = round(
        sum(
            float(
                player.get(
                    "estimated_season_points",
                    0.0,
                )
            )
            for player
            in bench_player_metrics
        ),
        2,
    )

    total_estimated_points = round(
        starter_estimated_points
        + bench_estimated_points,
        2,
    )

    roster_balance_score = (
        calculate_roster_balance_score(
            position_strengths,
        )
    )

    bench_depth_score = (
        calculate_bench_depth_score(
            bench_player_metrics,
        )
    )

    return {
        "team_id": (
            fantasy_team.id
        ),
        "team_name": (
            fantasy_team.name
        ),
        "league_id": (
            fantasy_team.league_id
        ),

        "season": (
            season
        ),
        "season_type": (
            season_type
        ),
        "scoring_format": (
            scoring_format
        ),

        "league_settings": {
            "team_count": (
                league_config.team_count
            ),
            "qb_slots": (
                league_config.qb_slots
            ),
            "rb_slots": (
                league_config.rb_slots
            ),
            "wr_slots": (
                league_config.wr_slots
            ),
            "te_slots": (
                league_config.te_slots
            ),
            "flex_slots": (
                league_config.flex_slots
            ),
            "superflex_slots": (
                league_config.superflex_slots
            ),
            "dst_slots": (
                league_config.dst_slots
            ),
            "bench_slots": (
                league_config.bench_slots
            ),
            "ir_slots": (
                league_config.ir_slots
            ),
            "draft_type": (
                league_config.draft_type
            ),
            "draft_rounds": (
                league_config.draft_rounds
            ),
        },

        "starter_slots": (
            list(
                starter_slots
            )
        ),

        "bench_slots": (
            list(
                bench_slots
            )
        ),

        "total_players": len(
            all_player_metrics,
        ),

        "starter_count": len(
            starter_player_metrics,
        ),

        "bench_count": len(
            bench_player_metrics,
        ),

        "starter_estimated_points": (
            starter_estimated_points
        ),

        "bench_estimated_points": (
            bench_estimated_points
        ),

        "total_estimated_points": (
            total_estimated_points
        ),

        "estimated_points_label": (
            f"Estimated "
            f"{scoring_format.upper()} "
            f"based on {season} production"
        ),

        "starter_completion": (
            starter_completion
        ),

        "open_starter_slot_names": (
            open_starter_slots
        ),

        "position_counts": (
            position_counts
        ),

        "starter_counts": (
            starter_counts
        ),

        "position_needs": (
            position_needs
        ),

        "position_strengths": (
            position_strengths
        ),

        "strongest_position": (
            strongest_position
        ),

        "weakest_position": (
            weakest_position
        ),

        "roster_balance_score": (
            roster_balance_score
        ),

        "roster_balance_label": (
            classify_score(
                roster_balance_score
            )
        ),

        "bench_depth_score": (
            bench_depth_score
        ),

        "bench_depth_label": (
            classify_score(
                bench_depth_score
            )
        ),

        "replacement_levels": (
            replacement_levels
        ),

        "players": (
            all_player_metrics
        ),
    }
