"""Replacement-level trade-value calculations for redraft fantasy football."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
    build_player_season_summary,
)
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from services.analytics_engine import (
    build_player_value_metrics,
    build_replacement_levels as analytics_build_replacement_levels,
    calculate_elite_player_premium as analytics_calculate_elite_player_premium,
    calculate_reliability_multiplier as analytics_calculate_reliability_multiplier,
    calculate_replacement_average as analytics_calculate_replacement_average,
    calculate_workload_bonus as analytics_calculate_workload_bonus,
)
from services.analytics_engine.league_config import (
    get_league_analytics_config,
)
from services.analytics_engine.player_metrics import (
    normalize_position,
)


SUPPORTED_POSITIONS = (
    "QB",
    "RB",
    "WR",
    "TE",
)

REPLACEMENT_WINDOW_RADIUS = 2
DEPTH_IMPACT_WEIGHT = 0.15
POSITION_NEED_WEIGHT = 1.5


def build_replacement_levels(
    *,
    database: Session,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
) -> dict[str, float]:
    """
    Return trade-compatible replacement levels from the Analytics Engine.

    Deprecated compatibility wrapper: AnalyticsService/Analytics Engine now
    owns replacement-level calculations.
    """
    replacement_levels = analytics_build_replacement_levels(
        database=database,
        season=season,
        season_type=season_type,
        scoring_format=scoring_format,
    )

    return {
        position: float(
            replacement_levels.get(
                position,
                0.0,
            )
        )
        for position in SUPPORTED_POSITIONS
    }


def calculate_replacement_average(
    *,
    ranked_values: list[float],
    replacement_rank: int,
) -> float:
    """
    Average players around a replacement cutoff.

    Deprecated compatibility wrapper around the Analytics Engine.
    """
    return analytics_calculate_replacement_average(
        ranked_values=ranked_values,
        replacement_rank=replacement_rank,
        window_radius=REPLACEMENT_WINDOW_RADIUS,
    )


def calculate_reliability_multiplier(
    games_played: int,
) -> float:
    """
    Return the shared reliability multiplier.

    Deprecated compatibility wrapper around the Analytics Engine.
    """
    return analytics_calculate_reliability_multiplier(
        games_played,
    )


def calculate_workload_bonus(
    *,
    position: str | None,
    attempts: int,
    carries: int,
    targets: int,
) -> float:
    """
    Return the shared workload bonus.

    Deprecated compatibility wrapper around the Analytics Engine.
    """
    return analytics_calculate_workload_bonus(
        position=position,
        attempts=attempts,
        carries=carries,
        targets=targets,
    )


def calculate_elite_player_premium(
    value_over_replacement: float,
) -> float:
    """
    Return the shared elite-player premium.

    Deprecated compatibility wrapper around the Analytics Engine.
    """
    return analytics_calculate_elite_player_premium(
        value_over_replacement,
    )


def calculate_trade_value_from_summary(
    *,
    summary: dict,
    replacement_levels: dict[str, float],
) -> dict:
    """Convert a season summary into a replacement-based trade value."""
    position = (
        summary.get("position")
        or ""
    ).upper()

    base_value = max(
        float(
            summary.get(
                "fantasy_points_per_game",
            )
            or 0
        ),
        0.0,
    )

    replacement_level = float(
        replacement_levels.get(
            position,
            0.0,
        )
    )

    # AnalyticsService/Analytics Engine is responsible for shared player
    # value, reliability, workload, elite-premium, and season-point metrics.
    metrics = build_player_value_metrics(
        fantasy_points_per_game=base_value,
        replacement_level=replacement_level,
        games_played=int(
            summary.get("games_played")
            or 0
        ),
        position=position,
        attempts=int(
            summary.get("attempts")
            or 0
        ),
        carries=int(
            summary.get("carries")
            or 0
        ),
        targets=int(
            summary.get("targets")
            or 0
        ),
    )

    trade_value = metrics["player_value"]
    value_over_replacement = metrics[
        "value_over_replacement"
    ]
    reliability_multiplier = metrics[
        "reliability_multiplier"
    ]
    workload_bonus = metrics["workload_bonus"]
    elite_player_premium = metrics[
        "elite_player_premium"
    ]

    explanation = (
        f"{summary['display_name']} averages "
        f"{base_value:.2f} fantasy points per game. "
        f"The {position or 'unknown'} replacement level is "
        f"{replacement_level:.2f}, producing "
        f"{value_over_replacement:.2f} points of value over replacement. "
        f"The reliability multiplier is "
        f"{reliability_multiplier:.2f}, the workload bonus is "
        f"{workload_bonus:.2f}, and the elite-player premium is "
        f"{elite_player_premium:.2f}."
    )

    return {
        "trade_value": trade_value,
        "base_value": round(
            base_value,
            2,
        ),
        "replacement_level": round(
            metrics["replacement_level"],
            2,
        ),
        "value_over_replacement": round(
            value_over_replacement,
            2,
        ),
        "reliability_multiplier": (
            reliability_multiplier
        ),
        "workload_bonus": workload_bonus,
        "elite_player_premium": (
            elite_player_premium
        ),
        "explanation": explanation,
    }


def build_trade_player_value(
    *,
    database: Session,
    player: Player,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
) -> dict:
    """Build one player's season summary and trade-value breakdown."""
    summary = build_player_season_summary(
        database=database,
        player=player,
        season=season,
        season_type=season_type,
        scoring_format=scoring_format,
    )

    value_details = (
        calculate_trade_value_from_summary(
            summary=summary,
            replacement_levels=(
                replacement_levels
            ),
        )
    )

    return {
        "player": summary,
        **value_details,
    }


def build_trade_side_result(
    player_values: list[dict],
) -> dict:
    """Aggregate all player values for one side of a trade."""
    total_value = round(
        sum(
            float(
                player["trade_value"]
            )
            for player in player_values
        ),
        2,
    )

    average_value = (
        round(
            total_value
            / len(player_values),
            2,
        )
        if player_values
        else 0.0
    )

    position_totals: defaultdict[
        str,
        float,
    ] = defaultdict(float)

    for item in player_values:
        position = (
            item["player"].get(
                "position"
            )
            or "UNKNOWN"
        ).upper()

        position_totals[position] += (
            float(
                item["trade_value"]
            )
        )

    return {
        "players": player_values,
        "total_value": total_value,
        "average_value": average_value,
        "position_totals": {
            position: round(
                value,
                2,
            )
            for position, value in sorted(
                position_totals.items()
            )
        },
    }


def calculate_fairness_score(
    team_a_value: float,
    team_b_value: float,
) -> float:
    """Return a fairness score between zero and one hundred."""
    highest_value = max(
        team_a_value,
        team_b_value,
    )

    if highest_value == 0:
        return 100.0

    difference = abs(
        team_a_value
        - team_b_value,
    )

    return round(
        max(
            0.0,
            100
            - (
                difference
                / highest_value
            )
            * 100,
        ),
        2,
    )


def get_trade_balance_label(
    score: float,
) -> str:
    """Return a user-facing balance label for raw value exchange."""
    if score >= 90:
        return "Very Balanced"

    if score >= 75:
        return "Reasonably Balanced"

    if score >= 55:
        return "Uneven"

    return "Very Uneven"


def determine_recommendation(
    value_difference: float,
    larger_total: float,
) -> tuple[str, str]:
    """Return a recommendation and winning side."""
    if larger_total == 0:
        return "FAIR", "EVEN"

    percentage_difference = (
        abs(value_difference)
        / larger_total
    )

    if percentage_difference <= 0.05:
        return "FAIR", "EVEN"

    if value_difference > 0:
        if percentage_difference >= 0.20:
            return (
                "STRONGLY_FAVOURS_TEAM_A",
                "TEAM_A",
            )

        return (
            "SLIGHTLY_FAVOURS_TEAM_A",
            "TEAM_A",
        )

    if percentage_difference >= 0.20:
        return (
            "STRONGLY_FAVOURS_TEAM_B",
            "TEAM_B",
        )

    return (
        "SLIGHTLY_FAVOURS_TEAM_B",
        "TEAM_B",
    )


def build_roster_adjusted_trade_impact(
    *,
    database: Session,
    fantasy_team_id: int | None,
    team_a_player_values: list[dict],
    team_b_player_values: list[dict],
    raw_value_delta: float,
    season: int,
    season_type: str | None,
    scoring_format: ScoringFormat,
    replacement_levels: dict[str, float],
) -> dict:
    """Estimate how accepting the trade changes the user's roster."""
    if fantasy_team_id is None:
        return unavailable_roster_impact(
            raw_value_delta=raw_value_delta,
            reason=(
                "Roster-adjusted analysis needs your saved fantasy team."
            ),
        )

    fantasy_team = database.get(
        FantasyTeam,
        fantasy_team_id,
    )

    if fantasy_team is None:
        return unavailable_roster_impact(
            raw_value_delta=raw_value_delta,
            reason=(
                f"Fantasy team {fantasy_team_id} was not found."
            ),
        )

    roster_rows = list(
        database.execute(
            select(FantasyRosterPlayer, Player)
            .join(
                Player,
                Player.gsis_id
                == FantasyRosterPlayer.player_id,
            )
            .where(
                FantasyRosterPlayer.fantasy_team_id
                == fantasy_team_id,
            )
        ).all()
    )

    if not roster_rows:
        return unavailable_roster_impact(
            raw_value_delta=raw_value_delta,
            reason=(
                "Your saved fantasy team does not have rostered players yet."
            ),
        )

    outgoing_ids = {
        str(
            player_value["player"][
                "player_id"
            ]
        )
        for player_value in team_a_player_values
    }

    roster_ids = {
        roster_player.player_id
        for roster_player, _player in roster_rows
    }

    missing_outgoing_ids = (
        outgoing_ids - roster_ids
    )

    if missing_outgoing_ids:
        return unavailable_roster_impact(
            raw_value_delta=raw_value_delta,
            reason=(
                "Roster-adjusted analysis needs Team A (You Send) players "
                "to be on your saved roster."
            ),
        )

    roster_values = [
        {
            **build_trade_player_value(
                database=database,
                player=player,
                season=season,
                season_type=season_type,
                scoring_format=scoring_format,
                replacement_levels=replacement_levels,
            ),
            "is_current_starter": bool(
                roster_player.is_starter
            ),
        }
        for roster_player, player in roster_rows
    ]

    incoming_values = [
        {
            **player_value,
            "is_current_starter": False,
        }
        for player_value in team_b_player_values
    ]

    post_trade_values = [
        player_value
        for player_value in roster_values
        if str(
            player_value["player"][
                "player_id"
            ]
        )
        not in outgoing_ids
    ] + incoming_values

    config = get_league_analytics_config(
        database=database,
        league_id=fantasy_team.league_id,
    )

    pre_lineup = score_trade_roster(
        player_values=roster_values,
        qb_slots=config.qb_slots,
        rb_slots=config.rb_slots,
        wr_slots=config.wr_slots,
        te_slots=config.te_slots,
        flex_slots=config.flex_slots,
        superflex_slots=config.superflex_slots,
        dst_slots=config.dst_slots,
        k_slots=config.k_slots,
        bench_slots=config.bench_slots,
    )
    post_lineup = score_trade_roster(
        player_values=post_trade_values,
        qb_slots=config.qb_slots,
        rb_slots=config.rb_slots,
        wr_slots=config.wr_slots,
        te_slots=config.te_slots,
        flex_slots=config.flex_slots,
        superflex_slots=config.superflex_slots,
        dst_slots=config.dst_slots,
        k_slots=config.k_slots,
        bench_slots=config.bench_slots,
    )

    starter_impact = round(
        post_lineup["starter_value"]
        - pre_lineup["starter_value"],
        2,
    )
    depth_impact = round(
        (
            post_lineup["depth_value"]
            - pre_lineup["depth_value"]
        )
        * DEPTH_IMPACT_WEIGHT,
        2,
    )
    replacement_adjustment = round(
        starter_impact
        - raw_value_delta,
        2,
    )
    position_need_adjustment = (
        calculate_position_need_adjustment(
            roster_values=roster_values,
            outgoing_values=team_a_player_values,
            incoming_values=team_b_player_values,
            qb_slots=config.qb_slots,
            rb_slots=config.rb_slots,
            wr_slots=config.wr_slots,
            te_slots=config.te_slots,
        )
    )
    net_roster_impact = round(
        starter_impact
        + depth_impact
        + position_need_adjustment,
        2,
    )

    return {
        "available": True,
        "unavailable_reason": None,
        "raw_value_delta": raw_value_delta,
        "replacement_adjustment": (
            replacement_adjustment
        ),
        "starter_impact": starter_impact,
        "position_need_adjustment": (
            position_need_adjustment
        ),
        "depth_impact": depth_impact,
        "net_roster_impact": net_roster_impact,
        "pre_trade_starter_value": round(
            pre_lineup["starter_value"],
            2,
        ),
        "post_trade_starter_value": round(
            post_lineup["starter_value"],
            2,
        ),
        "pre_trade_depth_value": round(
            pre_lineup["depth_value"],
            2,
        ),
        "post_trade_depth_value": round(
            post_lineup["depth_value"],
            2,
        ),
    }


def unavailable_roster_impact(
    *,
    raw_value_delta: float,
    reason: str,
) -> dict:
    """Return a structured unavailable roster-impact result."""
    return {
        "available": False,
        "unavailable_reason": reason,
        "raw_value_delta": raw_value_delta,
        "replacement_adjustment": None,
        "starter_impact": None,
        "position_need_adjustment": None,
        "depth_impact": None,
        "net_roster_impact": None,
        "pre_trade_starter_value": None,
        "post_trade_starter_value": None,
        "pre_trade_depth_value": None,
        "post_trade_depth_value": None,
    }


def score_trade_roster(
    *,
    player_values: list[dict],
    qb_slots: int,
    rb_slots: int,
    wr_slots: int,
    te_slots: int,
    flex_slots: int,
    superflex_slots: int,
    dst_slots: int,
    k_slots: int,
    bench_slots: int,
) -> dict[str, float]:
    """Score the best legal starter group plus top bench depth."""
    selected_ids: set[str] = set()
    starter_value = 0.0

    def select_best(
        positions: set[str],
        count: int,
    ) -> None:
        nonlocal starter_value
        candidates = [
            player_value
            for player_value in player_values
            if get_trade_player_position(
                player_value
            )
            in positions
            and get_trade_player_id(
                player_value
            )
            not in selected_ids
        ]
        candidates.sort(
            key=lambda item: float(
                item["trade_value"]
            ),
            reverse=True,
        )

        for player_value in candidates[
            : max(int(count), 0)
        ]:
            selected_ids.add(
                get_trade_player_id(
                    player_value
                )
            )
            starter_value += float(
                player_value["trade_value"]
            )

    select_best({"QB"}, qb_slots)
    select_best({"RB"}, rb_slots)
    select_best({"WR"}, wr_slots)
    select_best({"TE"}, te_slots)
    select_best({"DST"}, dst_slots)
    select_best({"K"}, k_slots)
    select_best({"RB", "WR", "TE"}, flex_slots)
    select_best(
        {"QB", "RB", "WR", "TE"},
        superflex_slots,
    )

    bench_candidates = [
        player_value
        for player_value in player_values
        if get_trade_player_id(
            player_value
        )
        not in selected_ids
    ]
    bench_candidates.sort(
        key=lambda item: float(
            item["trade_value"]
        ),
        reverse=True,
    )

    depth_value = sum(
        float(player_value["trade_value"])
        for player_value in bench_candidates[
            : max(int(bench_slots), 0)
        ]
    )

    return {
        "starter_value": round(
            starter_value,
            2,
        ),
        "depth_value": round(
            depth_value,
            2,
        ),
    }


def calculate_position_need_adjustment(
    *,
    roster_values: list[dict],
    outgoing_values: list[dict],
    incoming_values: list[dict],
    qb_slots: int,
    rb_slots: int,
    wr_slots: int,
    te_slots: int,
) -> float:
    """Reward moves that address thin direct starter positions."""
    requirements = {
        "QB": max(int(qb_slots), 0),
        "RB": max(int(rb_slots), 0),
        "WR": max(int(wr_slots), 0),
        "TE": max(int(te_slots), 0),
    }
    counts: defaultdict[str, int] = (
        defaultdict(int)
    )

    for player_value in roster_values:
        position = get_trade_player_position(
            player_value
        )
        if position in requirements:
            counts[position] += 1

    def need_score(
        player_value: dict,
    ) -> float:
        position = get_trade_player_position(
            player_value
        )
        required = requirements.get(
            position,
            0,
        )
        if required <= 0:
            return 0.0

        count = counts.get(
            position,
            0,
        )
        if count <= required:
            return POSITION_NEED_WEIGHT

        if count == required + 1:
            return POSITION_NEED_WEIGHT / 2

        return -POSITION_NEED_WEIGHT / 3

    incoming_score = sum(
        need_score(player_value)
        for player_value in incoming_values
    )
    outgoing_score = sum(
        need_score(player_value)
        for player_value in outgoing_values
    )

    return round(
        incoming_score - outgoing_score,
        2,
    )


def get_trade_player_position(
    player_value: dict,
) -> str:
    """Return normalized position for a trade-value dict."""
    return normalize_position(
        player_value["player"].get(
            "position"
        )
    )


def get_trade_player_id(
    player_value: dict,
) -> str:
    """Return player id for a trade-value dict."""
    return str(
        player_value["player"][
            "player_id"
        ]
    )


def determine_algorithm_verdict(
    *,
    raw_value_delta: float,
    roster_impact: dict,
) -> str:
    """Return the deterministic verdict from roster-adjusted impact."""
    decision_value = (
        float(
            roster_impact[
                "net_roster_impact"
            ]
        )
        if roster_impact.get(
            "available"
        )
        and roster_impact.get(
            "net_roster_impact"
        )
        is not None
        else raw_value_delta
    )

    if decision_value >= 5:
        return "ACCEPT"

    if decision_value >= 1:
        return "LEAN_ACCEPT"

    if decision_value <= -5:
        return "REJECT"

    if decision_value <= -1:
        return "LEAN_REJECT"

    return "NEUTRAL"


def algorithm_verdict_to_action(
    verdict: str,
) -> str:
    """Map rich deterministic verdict to the compatibility action."""
    if verdict in {
        "ACCEPT",
        "LEAN_ACCEPT",
    }:
        return "accept"

    if verdict in {
        "REJECT",
        "LEAN_REJECT",
    }:
        return "reject"

    return "hold"


def algorithm_verdict_to_legacy_recommendation(
    verdict: str,
) -> tuple[str, str]:
    """Map rich deterministic verdict to the legacy recommendation shape."""
    if verdict == "ACCEPT":
        return (
            "STRONGLY_FAVOURS_TEAM_B",
            "TEAM_B",
        )

    if verdict == "LEAN_ACCEPT":
        return (
            "SLIGHTLY_FAVOURS_TEAM_B",
            "TEAM_B",
        )

    if verdict == "REJECT":
        return (
            "STRONGLY_FAVOURS_TEAM_A",
            "TEAM_A",
        )

    if verdict == "LEAN_REJECT":
        return (
            "SLIGHTLY_FAVOURS_TEAM_A",
            "TEAM_A",
        )

    return "FAIR", "EVEN"


def build_deterministic_trade_reasons(
    *,
    raw_value_delta: float,
    raw_value_delta_percent: float,
    roster_impact: dict,
    verdict: str,
) -> list[str]:
    """Build 2-4 concise reasons for the deterministic verdict."""
    reasons = [
        (
            f"You gain {raw_value_delta:+.2f} in raw player value "
            f"({raw_value_delta_percent:+.1f}%)."
            if raw_value_delta >= 0
            else f"You lose {raw_value_delta:.2f} in raw player value "
            f"({raw_value_delta_percent:.1f}%)."
        )
    ]

    if not roster_impact.get(
        "available"
    ):
        reasons.append(
            roster_impact.get(
                "unavailable_reason"
            )
            or "Roster-adjusted impact is unavailable."
        )
        reasons.append(
            "Final deterministic verdict falls back to raw value until roster context is available."
        )
        return reasons[:4]

    starter_impact = float(
        roster_impact[
            "starter_impact"
        ]
        or 0.0
    )
    replacement_adjustment = float(
        roster_impact[
            "replacement_adjustment"
        ]
        or 0.0
    )
    depth_impact = float(
        roster_impact[
            "depth_impact"
        ]
        or 0.0
    )
    position_need_adjustment = float(
        roster_impact[
            "position_need_adjustment"
        ]
        or 0.0
    )
    net_roster_impact = float(
        roster_impact[
            "net_roster_impact"
        ]
        or 0.0
    )

    reasons.append(
        f"Starter lineup impact is {starter_impact:+.2f} after replacing outgoing players."
    )

    if abs(
        replacement_adjustment
    ) >= 1:
        reasons.append(
            f"Replacement adjustment is {replacement_adjustment:+.2f}, bridging raw value to your actual lineup."
        )
    elif abs(
        depth_impact
    ) >= 0.5:
        reasons.append(
            f"Bench/depth impact is {depth_impact:+.2f} after weighting backup value."
        )

    if abs(
        position_need_adjustment
    ) >= 0.5:
        reasons.append(
            f"Position-need adjustment is {position_need_adjustment:+.2f} based on your current roster shape."
        )

    reasons.append(
        f"Net roster impact is {net_roster_impact:+.2f}, so Fantasy IQ marks this as {format_algorithm_verdict(verdict)}."
    )

    return reasons[:4]


def build_roster_adjusted_trade_summary(
    *,
    verdict: str,
    raw_value_delta: float,
    roster_impact: dict,
) -> str:
    """Build final deterministic summary focused on roster-adjusted result."""
    label = format_algorithm_verdict(
        verdict
    )

    if not roster_impact.get(
        "available"
    ):
        return (
            f"Fantasy IQ says {label}. Raw value delta is "
            f"{raw_value_delta:+.2f}; roster-adjusted impact is unavailable, "
            "so the deterministic verdict uses raw trade value."
        )

    net_roster_impact = float(
        roster_impact[
            "net_roster_impact"
        ]
        or 0.0
    )
    starter_impact = float(
        roster_impact[
            "starter_impact"
        ]
        or 0.0
    )

    if raw_value_delta > 0 and net_roster_impact < 0:
        return (
            f"Fantasy IQ says {label}. You gain {raw_value_delta:+.2f} raw "
            "player value, but the simulated roster impact is "
            f"{net_roster_impact:+.2f} because your starting lineup changes by "
            f"{starter_impact:+.2f} after replacements."
        )

    if raw_value_delta < 0 and net_roster_impact > 0:
        return (
            f"Fantasy IQ says {label}. You lose {raw_value_delta:.2f} raw "
            "player value, but the simulated roster impact is "
            f"{net_roster_impact:+.2f} because the deal improves your lineup fit."
        )

    return (
        f"Fantasy IQ says {label}. Raw value delta is {raw_value_delta:+.2f} "
        f"and roster-adjusted impact is {net_roster_impact:+.2f}."
    )


def format_algorithm_verdict(
    verdict: str,
) -> str:
    """Format a deterministic verdict for readable copy."""
    return verdict.replace(
        "_",
        " ",
    ).title()


def build_trade_summary(
    *,
    team_a_value: float,
    team_b_value: float,
    fairness_score: float,
    recommendation: str,
) -> str:
    """Build a plain-language trade recommendation."""
    if recommendation == "FAIR":
        return (
            "This trade is closely balanced. "
            f"Team A (You Send) has a total value of {team_a_value:.2f}, "
            f"while Team B (You Receive) has a total value of {team_b_value:.2f}. "
            f"The fairness score is {fairness_score:.1f}."
        )

    favoured_side = (
        "Team A (You Send)"
        if "TEAM_A" in recommendation
        else "Team B (You Receive)"
    )

    strength = (
        "strongly"
        if recommendation.startswith(
            "STRONGLY"
        )
        else "slightly"
    )

    return (
        f"This trade {strength} favours {favoured_side}. "
        f"Team A (You Send) has a total value of {team_a_value:.2f}, "
        f"while Team B (You Receive) has a total value of {team_b_value:.2f}. "
        f"The fairness score is {fairness_score:.1f}."
    )
