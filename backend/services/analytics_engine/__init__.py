"""Public exports for the Fantasy IQ Analytics Engine."""

from services.analytics_engine.analytics_service import (
    AnalyticsService,
)
from services.analytics_engine.league_config import (
    LeagueAnalyticsConfig,
    build_starter_requirements,
    calculate_replacement_ranks,
    get_league_analytics_config,
)
from services.analytics_engine.league_metrics import (
    build_league_metrics,
    build_position_leaders,
    calculate_league_power_score,
    calculate_normalized_score,
)
from services.analytics_engine.player_metrics import (
    build_player_value_metrics,
    calculate_elite_player_premium,
    calculate_estimated_season_points,
    calculate_fantasy_points_per_game,
    calculate_player_workload_bonus,
    calculate_reliability_multiplier,
    calculate_value_over_replacement,
    calculate_workload_bonus,
    normalize_position,
)
from services.analytics_engine.positional_analysis import (
    PositionalPlayerValue,
    build_positional_rankings,
    build_replacement_levels,
    build_replacement_levels_from_values,
    calculate_positional_scarcity_bonus,
    calculate_replacement_average,
    calculate_scarcity_bonuses,
    detect_position_tiers,
    fetch_positional_player_values,
    group_values_by_position,
)
from services.analytics_engine.team_metrics import (
    TeamRosterEntry,
    build_bench_slots,
    build_starter_slots,
    build_team_metrics,
    calculate_bench_depth_score,
    calculate_open_starter_slots,
    calculate_position_counts,
    calculate_position_strengths,
    calculate_roster_balance_score,
    calculate_starter_completion,
    calculate_starter_position_counts,
    calculate_team_position_needs,
    classify_score,
    determine_strongest_position,
    determine_weakest_position,
    empty_position_counts,
    is_bench_slot,
    is_starter_slot,
    normalize_position_counts,
    normalize_roster_slot,
    roster_slot_label,
)


__all__ = [
    "AnalyticsService",
    "LeagueAnalyticsConfig",
    "PositionalPlayerValue",
    "TeamRosterEntry",

    "build_bench_slots",
    "build_league_metrics",
    "build_player_value_metrics",
    "build_position_leaders",
    "build_positional_rankings",
    "build_replacement_levels",
    "build_replacement_levels_from_values",
    "build_starter_requirements",
    "build_starter_slots",
    "build_team_metrics",

    "calculate_bench_depth_score",
    "calculate_elite_player_premium",
    "calculate_estimated_season_points",
    "calculate_fantasy_points_per_game",
    "calculate_league_power_score",
    "calculate_normalized_score",
    "calculate_open_starter_slots",
    "calculate_player_workload_bonus",
    "calculate_position_counts",
    "calculate_position_strengths",
    "calculate_positional_scarcity_bonus",
    "calculate_reliability_multiplier",
    "calculate_replacement_average",
    "calculate_replacement_ranks",
    "calculate_roster_balance_score",
    "calculate_scarcity_bonuses",
    "calculate_starter_completion",
    "calculate_starter_position_counts",
    "calculate_team_position_needs",
    "calculate_value_over_replacement",
    "calculate_workload_bonus",

    "classify_score",
    "detect_position_tiers",
    "determine_strongest_position",
    "determine_weakest_position",

    "empty_position_counts",
    "fetch_positional_player_values",
    "get_league_analytics_config",
    "group_values_by_position",

    "is_bench_slot",
    "is_starter_slot",

    "normalize_position",
    "normalize_position_counts",
    "normalize_roster_slot",

    "roster_slot_label",
]