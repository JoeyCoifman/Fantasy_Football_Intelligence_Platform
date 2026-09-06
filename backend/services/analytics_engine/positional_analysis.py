"""Reusable positional analytics for Fantasy IQ."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    scoring_column,
    season_filters,
)
from models.weekly_fantasy_stat import (
    WeeklyFantasyStat,
)
from services.analytics_engine.constants import (
    SUPPORTED_FANTASY_POSITIONS,
)
from services.analytics_engine.league_config import (
    LeagueAnalyticsConfig,
    calculate_replacement_ranks,
)
from services.analytics_engine.player_metrics import (
    normalize_position,
)
from services.player_projection_service import (
    PROJECTED_2026_POSITIONS,
    fetch_player_projection_map,
)


# ---------------------------------------------------------------------------
# POSITIONAL ANALYSIS CONSTANTS
# ---------------------------------------------------------------------------

REPLACEMENT_WINDOW_RADIUS = 2

SCARCITY_LOOKAHEAD_PLAYERS = 4
MAX_SCARCITY_BONUS = 10.0
SCARCITY_SCALE = 1.5

TIER_DROP_THRESHOLD = 3.0


# These values are used only when no league-specific configuration is supplied.
# This preserves backwards compatibility for analytics calls that do not yet
# know which fantasy league they belong to.
DEFAULT_REPLACEMENT_RANKS: dict[str, int] = {
    "QB": 12,
    "RB": 30,
    "WR": 36,
    "TE": 12,
    "DST": 12,
    "K": 12,
}


@dataclass(frozen=True)
class PositionalPlayerValue:
    """One player's value used for positional analysis."""

    player_id: str
    position: str
    games_played: int
    total_fantasy_points: float
    fantasy_points_per_game: float


# ---------------------------------------------------------------------------
# REPLACEMENT LEVEL
# ---------------------------------------------------------------------------


def calculate_replacement_average(
    *,
    ranked_values: list[float],
    replacement_rank: int,
    window_radius: int = REPLACEMENT_WINDOW_RADIUS,
) -> float:
    """
    Calculate replacement level around a one-based positional rank.

    A small group around the cutoff is averaged so one unusual player
    does not determine the complete replacement baseline.
    """

    if not ranked_values:
        return 0.0

    safe_replacement_rank = max(
        int(replacement_rank),
        1,
    )

    safe_window_radius = max(
        int(window_radius),
        0,
    )

    cutoff_index = (
        safe_replacement_rank - 1
    )

    start_index = max(
        cutoff_index - safe_window_radius,
        0,
    )

    end_index = min(
        cutoff_index
        + safe_window_radius
        + 1,
        len(ranked_values),
    )

    replacement_window = (
        ranked_values[
            start_index:end_index
        ]
    )

    if not replacement_window:
        replacement_window = [
            ranked_values[-1]
        ]

    return round(
        sum(replacement_window)
        / len(replacement_window),
        2,
    )


def build_replacement_levels_from_values(
    position_values: dict[
        str,
        list[float],
    ],
    *,
    replacement_ranks: dict[
        str,
        int,
    ]
    | None = None,
) -> dict[str, float]:
    """
    Calculate replacement levels from pre-aggregated positional PPG values.

    When replacement_ranks is supplied, the cutoff for each position is
    derived from the selected fantasy league.

    When it is omitted, Fantasy IQ uses the legacy default replacement
    ranks for backwards compatibility.

    Values should represent fantasy points per game and may be supplied
    in any order.
    """

    effective_replacement_ranks = (
        replacement_ranks
        or DEFAULT_REPLACEMENT_RANKS
    )

    replacement_levels: dict[
        str,
        float,
    ] = {}

    for position in (
        SUPPORTED_FANTASY_POSITIONS
    ):
        normalized_position = (
            normalize_position(
                position,
            )
        )

        ranked_values = sorted(
            (
                max(
                    float(value),
                    0.0,
                )
                for value
                in position_values.get(
                    normalized_position,
                    [],
                )
            ),
            reverse=True,
        )

        replacement_rank = (
            effective_replacement_ranks.get(
                normalized_position,
                DEFAULT_REPLACEMENT_RANKS.get(
                    normalized_position,
                    12,
                ),
            )
        )

        replacement_levels[
            normalized_position
        ] = (
            calculate_replacement_average(
                ranked_values=(
                    ranked_values
                ),
                replacement_rank=(
                    replacement_rank
                ),
            )
        )

    return replacement_levels


# ---------------------------------------------------------------------------
# HISTORICAL DATABASE PLAYER AGGREGATION
# ---------------------------------------------------------------------------


def fetch_positional_player_values(
    *,
    database: Session,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
) -> list[PositionalPlayerValue]:
    """
    Aggregate historical player fantasy production for positional analytics.

    Each returned row represents one player and position for the selected
    season, season type, and fantasy scoring format.
    """

    points_column = scoring_column(
        scoring_format,
    )

    filters = season_filters(
        season=season,
        season_type=season_type,
    )

    filters.append(
        WeeklyFantasyStat.position.in_(
            (
                "QB",
                "RB",
                "WR",
                "TE",
                "DST",
                "DEF",
                "K",
            )
        )
    )

    statement = (
        select(
            WeeklyFantasyStat.player_id.label(
                "player_id",
            ),
            WeeklyFantasyStat.position.label(
                "position",
            ),
            func.count(
                func.distinct(
                    WeeklyFantasyStat.game_id,
                )
            ).label(
                "games_played",
            ),
            func.coalesce(
                func.sum(
                    points_column
                ),
                0,
            ).label(
                "total_fantasy_points",
            ),
        )
        .where(
            *filters
        )
        .group_by(
            WeeklyFantasyStat.player_id,
            WeeklyFantasyStat.position,
        )
    )

    rows = database.execute(
        statement,
    ).all()

    values: list[
        PositionalPlayerValue
    ] = []

    for row in rows:
        player_id = (
            row.player_id or ""
        ).strip()

        position = normalize_position(
            row.position,
        )

        games_played = max(
            int(
                row.games_played
                or 0
            ),
            0,
        )

        total_fantasy_points = max(
            float(
                row.total_fantasy_points
                or 0
            ),
            0.0,
        )

        if (
            not player_id
            or position
            not in (
                SUPPORTED_FANTASY_POSITIONS
            )
            or games_played == 0
        ):
            continue

        fantasy_points_per_game = (
            round(
                total_fantasy_points
                / games_played,
                2,
            )
        )

        values.append(
            PositionalPlayerValue(
                player_id=player_id,
                position=position,
                games_played=(
                    games_played
                ),
                total_fantasy_points=(
                    round(
                        total_fantasy_points,
                        2,
                    )
                ),
                fantasy_points_per_game=(
                    fantasy_points_per_game
                ),
            )
        )

    return values


# ---------------------------------------------------------------------------
# 2026 PROJECTION PLAYER VALUES
# ---------------------------------------------------------------------------


def fetch_2026_projected_player_values(
    *,
    database: Session,
    scoring_format: ScoringFormat,
) -> list[PositionalPlayerValue]:
    """
    Load forward-looking 2026 player values from the 2026 projection upload.

    The 2026 upload currently contains projected PPR PPG for:
    - QB
    - RB
    - WR
    - TE

    Historical WeeklyFantasyStat data remains separate.
    """

    if scoring_format != "ppr":
        return []

    projections = fetch_player_projection_map(
        database=database,
        season=2026,
        scoring_format=scoring_format,
        positions=PROJECTED_2026_POSITIONS,
        require_projected_ppg=True,
    )

    values: list[
        PositionalPlayerValue
    ] = []

    for projection in projections.values():
        player_id = (
            projection.player_id or ""
        ).strip()

        position = normalize_position(
            projection.position,
        )

        projected_ppg = max(
            float(
                projection.projected_ppg
                or 0
            ),
            0.0,
        )

        if (
            not player_id
            or position
            not in (
                SUPPORTED_FANTASY_POSITIONS
            )
        ):
            continue

        values.append(
            PositionalPlayerValue(
                player_id=player_id,
                position=position,

                # Projection values are forward-looking.
                games_played=0,

                # The upload supplies projected PPG, not season totals.
                total_fantasy_points=0.0,

                fantasy_points_per_game=(
                    round(
                        projected_ppg,
                        2,
                    )
                ),
            )
        )

    return values


def build_2026_hybrid_player_values(
    *,
    database: Session,
    scoring_format: ScoringFormat,
    season_type: str | None = "REG",
) -> list[PositionalPlayerValue]:
    """
    Build the player-value pool used for 2026 PPR analytics.

    Primary source:
        2026 projected PPG from the projection upload.

    Fallback source:
        2025 historical PPG for positions not represented in the upload.

    This currently allows K to retain a useful historical baseline.

    DST remains unsupported if neither projection nor historical
    player-level data exists.
    """

    projected_values = (
        fetch_2026_projected_player_values(
            database=database,
            scoring_format=(
                scoring_format
            ),
        )
    )

    historical_values = (
        fetch_positional_player_values(
            database=database,
            season=2025,
            season_type=(
                season_type
            ),
            scoring_format=(
                scoring_format
            ),
        )
    )

    projected_positions = {
        normalize_position(
            player.position
        )
        for player
        in projected_values
        if player.position
    }

    hybrid_values = list(
        projected_values
    )

    for player in historical_values:
        position = normalize_position(
            player.position,
        )

        # If 2026 projections exist for the position,
        # the projection upload owns that entire positional pool.
        if (
            position
            in projected_positions
        ):
            continue

        hybrid_values.append(
            player
        )

    return hybrid_values


# ---------------------------------------------------------------------------
# POSITION GROUPING
# ---------------------------------------------------------------------------


def group_values_by_position(
    player_values: Iterable[
        PositionalPlayerValue
    ],
) -> dict[
    str,
    list[
        PositionalPlayerValue
    ],
]:
    """
    Group and rank player values by normalized fantasy position.
    """

    grouped_values: defaultdict[
        str,
        list[
            PositionalPlayerValue
        ],
    ] = defaultdict(
        list
    )

    for player_value in (
        player_values
    ):
        position = normalize_position(
            player_value.position,
        )

        if (
            position
            not in (
                SUPPORTED_FANTASY_POSITIONS
            )
        ):
            continue

        grouped_values[
            position
        ].append(
            player_value
        )

    return {
        position: sorted(
            values,
            key=lambda item: (
                item.fantasy_points_per_game,
                item.total_fantasy_points,
                item.player_id,
            ),
            reverse=True,
        )
        for (
            position,
            values,
        )
        in grouped_values.items()
    }


# ---------------------------------------------------------------------------
# LEAGUE-AWARE REPLACEMENT LEVELS
# ---------------------------------------------------------------------------


def build_replacement_levels(
    *,
    database: Session,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
    league_config: (
        LeagueAnalyticsConfig
        | None
    ) = None,
) -> dict[str, float]:
    """
    Calculate replacement levels by position.

    For 2026 PPR:
        QB/RB/WR/TE use the forward-looking 2026 projection upload.

        Positions not represented by the upload may fall back to
        2025 historical production.

        If DST still has no valid player-value pool, Fantasy IQ removes
        DST from the returned replacement levels instead of presenting
        a misleading zero baseline.

    For all other seasons and formats:
        Fantasy IQ continues using historical WeeklyFantasyStat data.

    If a LeagueAnalyticsConfig is supplied, positional replacement cutoffs
    are derived dynamically from league size and roster settings.

    Otherwise, legacy Fantasy IQ replacement ranks are used.
    """

    if (
        season == 2026
        and scoring_format == "ppr"
    ):
        player_values = (
            build_2026_hybrid_player_values(
                database=database,
                scoring_format=(
                    scoring_format
                ),
                season_type=(
                    season_type
                ),
            )
        )

    else:
        player_values = (
            fetch_positional_player_values(
                database=database,
                season=season,
                season_type=(
                    season_type
                ),
                scoring_format=(
                    scoring_format
                ),
            )
        )

    grouped_values = (
        group_values_by_position(
            player_values,
        )
    )

    position_ppg_values = {
        position: [
            player.fantasy_points_per_game
            for player
            in grouped_values.get(
                position,
                [],
            )
        ]
        for position
        in SUPPORTED_FANTASY_POSITIONS
    }

    if league_config is None:
        replacement_ranks = (
            DEFAULT_REPLACEMENT_RANKS.copy()
        )

    else:
        replacement_ranks = (
            calculate_replacement_ranks(
                league_config,
            )
        )

        # Preserve the legacy K baseline if an older config omits it.
        if (
            "K"
            in (
                SUPPORTED_FANTASY_POSITIONS
            )
            and "K"
            not in replacement_ranks
        ):
            replacement_ranks[
                "K"
            ] = (
                DEFAULT_REPLACEMENT_RANKS[
                    "K"
                ]
            )

    replacement_levels = (
        build_replacement_levels_from_values(
            position_ppg_values,
            replacement_ranks=(
                replacement_ranks
            ),
        )
    )

    # The 2026 upload currently does not provide DST projections.
    #
    # Do not expose a DST baseline for 2026 PPR because downstream
    # VOR/scarcity logic could mistake a historical or zero fallback for
    # a real forward-looking projection baseline.
    if (
        season == 2026
        and scoring_format == "ppr"
    ):
        replacement_levels.pop(
            "DST",
            None,
        )

    return replacement_levels


# ---------------------------------------------------------------------------
# POSITIONAL SCARCITY
# ---------------------------------------------------------------------------


def calculate_positional_scarcity_bonus(
    *,
    player_value: float,
    remaining_position_values: list[
        float
    ],
    player_index: int = 0,
    lookahead: int = (
        SCARCITY_LOOKAHEAD_PLAYERS
    ),
) -> float:
    """
    Calculate scarcity from the drop to the next positional options.

    The function compares the current player with several players below
    them at the same position. A larger drop produces a larger bonus.
    """

    if not remaining_position_values:
        return 0.0

    ranked_values = sorted(
        (
            max(
                float(value),
                0.0,
            )
            for value
            in remaining_position_values
        ),
        reverse=True,
    )

    safe_player_index = max(
        int(player_index),
        0,
    )

    safe_lookahead = max(
        int(lookahead),
        1,
    )

    if (
        safe_player_index
        >= len(ranked_values)
    ):
        return 0.0

    current_value = max(
        float(player_value),
        0.0,
    )

    next_values = (
        ranked_values[
            safe_player_index + 1:
            safe_player_index
            + 1
            + safe_lookahead
        ]
    )

    if not next_values:
        return min(
            round(
                current_value
                * 0.10,
                2,
            ),
            MAX_SCARCITY_BONUS,
        )

    next_group_average = (
        sum(next_values)
        / len(next_values)
    )

    value_drop = max(
        current_value
        - next_group_average,
        0.0,
    )

    scarcity_bonus = (
        value_drop
        * SCARCITY_SCALE
    )

    return round(
        min(
            scarcity_bonus,
            MAX_SCARCITY_BONUS,
        ),
        2,
    )


def calculate_scarcity_bonuses(
    player_values: list[
        PositionalPlayerValue
    ],
) -> dict[str, float]:
    """
    Calculate scarcity bonuses for a complete available-player pool.

    Results are keyed by player ID.
    """

    grouped_values = (
        group_values_by_position(
            player_values,
        )
    )

    scarcity_bonuses: dict[
        str,
        float,
    ] = {}

    for position_values in (
        grouped_values.values()
    ):
        ranked_ppg_values = [
            player.fantasy_points_per_game
            for player
            in position_values
        ]

        for (
            index,
            player,
        ) in enumerate(
            position_values
        ):
            scarcity_bonuses[
                player.player_id
            ] = (
                calculate_positional_scarcity_bonus(
                    player_value=(
                        player.fantasy_points_per_game
                    ),
                    remaining_position_values=(
                        ranked_ppg_values
                    ),
                    player_index=(
                        index
                    ),
                )
            )

    return scarcity_bonuses


# ---------------------------------------------------------------------------
# POSITION TIERS
# ---------------------------------------------------------------------------


def detect_position_tiers(
    values: list[float],
    *,
    drop_threshold: float = (
        TIER_DROP_THRESHOLD
    ),
) -> list[int]:
    """
    Assign tier numbers using meaningful consecutive value drop-offs.

    Tier numbering begins at one.
    """

    if not values:
        return []

    ranked_values = sorted(
        (
            max(
                float(value),
                0.0,
            )
            for value
            in values
        ),
        reverse=True,
    )

    safe_drop_threshold = max(
        float(
            drop_threshold
        ),
        0.0,
    )

    tiers: list[int] = [
        1
    ]

    current_tier = 1

    for (
        previous_value,
        current_value,
    ) in zip(
        ranked_values,
        ranked_values[1:],
    ):
        value_drop = (
            previous_value
            - current_value
        )

        if (
            value_drop
            >= safe_drop_threshold
        ):
            current_tier += 1

        tiers.append(
            current_tier
        )

    return tiers


# ---------------------------------------------------------------------------
# POSITIONAL RANKINGS
# ---------------------------------------------------------------------------


def build_positional_rankings(
    player_values: Iterable[
        PositionalPlayerValue
    ],
) -> dict[
    str,
    dict[str, int],
]:
    """
    Return each player's positional rank.

    Example:
    {
        "RB": {
            "player-id": 1
        }
    }
    """

    grouped_values = (
        group_values_by_position(
            player_values,
        )
    )

    return {
        position: {
            player.player_id: rank
            for (
                rank,
                player,
            )
            in enumerate(
                values,
                start=1,
            )
        }
        for (
            position,
            values,
        )
        in grouped_values.items()
    }
