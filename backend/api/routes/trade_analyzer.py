"""FastAPI routes for trade analysis."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import require_player
from app.database import get_db
from schemas.trade_analyzer import (
    TradeAnalyzeRequest,
    TradeAnalyzeResponse,
)
from services.analytics_engine import (
    AnalyticsService,
)
from services.ai_advisor import AIAdvisorService
from services.ai_advisor.decision import (
    resolve_trade_ai_decision,
)
from services.trade_value import (
    SUPPORTED_POSITIONS,
    build_trade_player_value,
    build_trade_side_result,
    build_deterministic_trade_reasons,
    build_roster_adjusted_trade_impact,
    build_roster_adjusted_trade_summary,
    calculate_fairness_score,
    determine_algorithm_verdict,
    algorithm_verdict_to_action,
    algorithm_verdict_to_legacy_recommendation,
    get_trade_balance_label,
)


router = APIRouter(
    prefix="/trade-analyzer",
    tags=["Trade Analyzer"],
)
logger = logging.getLogger(__name__)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "/analyze",
    response_model=TradeAnalyzeResponse,
)
def analyze_trade(
    payload: TradeAnalyzeRequest,
    database: DatabaseSession,
) -> TradeAnalyzeResponse:
    """Analyze a redraft fantasy-football trade."""
    overlapping_players = set(
        payload.team_a_player_ids,
    ).intersection(
        payload.team_b_player_ids,
    )

    if overlapping_players:
        raise HTTPException(
            status_code=400,
            detail=(
                "The same player cannot appear on both sides "
                "of the trade."
            ),
        )

    if len(
        set(payload.team_a_player_ids),
    ) != len(payload.team_a_player_ids):
        raise HTTPException(
            status_code=400,
            detail=(
                "Team A contains duplicate player IDs."
            ),
        )

    if len(
        set(payload.team_b_player_ids),
    ) != len(payload.team_b_player_ids):
        raise HTTPException(
            status_code=400,
            detail=(
                "Team B contains duplicate player IDs."
            ),
        )

    analytics_replacement_levels = AnalyticsService(
        database,
    ).get_replacement_levels(
        season=payload.season,
        season_type=payload.season_type,
        scoring_format=payload.scoring_format,
    )
    replacement_levels = {
        position: float(
            analytics_replacement_levels.get(
                position,
                0.0,
            )
        )
        for position in SUPPORTED_POSITIONS
    }

    if not any(
        value > 0
        for value in replacement_levels.values()
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Trade analysis is unavailable for "
                f"{payload.season} because player statistics "
                "have not been published yet."
            ),
        )

    team_a_players = [
        require_player(
            database,
            player_id,
        )
        for player_id in payload.team_a_player_ids
    ]

    team_b_players = [
        require_player(
            database,
            player_id,
        )
        for player_id in payload.team_b_player_ids
    ]

    team_a_player_values = [
        build_trade_player_value(
            database=database,
            player=player,
            season=payload.season,
            season_type=payload.season_type,
            scoring_format=payload.scoring_format,
            replacement_levels=replacement_levels,
        )
        for player in team_a_players
    ]

    team_b_player_values = [
        build_trade_player_value(
            database=database,
            player=player,
            season=payload.season,
            season_type=payload.season_type,
            scoring_format=payload.scoring_format,
            replacement_levels=replacement_levels,
        )
        for player in team_b_players
    ]

    all_player_values = (
        team_a_player_values
        + team_b_player_values
    )

    if all(
        player_value["player"]["games_played"] == 0
        for player_value in all_player_values
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"None of the selected players have statistics "
                f"for the {payload.season} season."
            ),
        )

    team_a_result = build_trade_side_result(
        team_a_player_values,
    )

    team_b_result = build_trade_side_result(
        team_b_player_values,
    )

    team_a_value = team_a_result["total_value"]
    team_b_value = team_b_result["total_value"]

    value_difference = round(
        team_a_value - team_b_value,
        2,
    )
    raw_value_delta = round(
        team_b_value - team_a_value,
        2,
    )
    raw_value_delta_percent = (
        round(
            (
                raw_value_delta
                / team_a_value
            )
            * 100,
            1,
        )
        if team_a_value
        else 0.0
    )

    fairness_score = calculate_fairness_score(
        team_a_value,
        team_b_value,
    )
    trade_balance_label = get_trade_balance_label(
        fairness_score
    )

    roster_impact = build_roster_adjusted_trade_impact(
        database=database,
        fantasy_team_id=payload.fantasy_team_id,
        team_a_player_values=team_a_player_values,
        team_b_player_values=team_b_player_values,
        raw_value_delta=raw_value_delta,
        season=payload.season,
        season_type=payload.season_type,
        scoring_format=payload.scoring_format,
        replacement_levels=replacement_levels,
    )
    algorithm_verdict = determine_algorithm_verdict(
        raw_value_delta=raw_value_delta,
        roster_impact=roster_impact,
    )
    algorithm_action = algorithm_verdict_to_action(
        algorithm_verdict
    )
    recommendation, winning_side = (
        algorithm_verdict_to_legacy_recommendation(
            algorithm_verdict
        )
    )
    deterministic_reasons = (
        build_deterministic_trade_reasons(
            raw_value_delta=raw_value_delta,
            raw_value_delta_percent=raw_value_delta_percent,
            roster_impact=roster_impact,
            verdict=algorithm_verdict,
        )
    )
    summary = build_roster_adjusted_trade_summary(
        verdict=algorithm_verdict,
        raw_value_delta=raw_value_delta,
        roster_impact=roster_impact,
    )

    response = TradeAnalyzeResponse(
        season=payload.season,
        season_type=payload.season_type,
        scoring_format=payload.scoring_format,
        replacement_levels=replacement_levels,
        team_a=team_a_result,
        team_b=team_b_result,
        value_difference=value_difference,
        raw_value_sent=team_a_value,
        raw_value_received=team_b_value,
        raw_value_delta=raw_value_delta,
        raw_value_delta_percent=raw_value_delta_percent,
        fairness_score=fairness_score,
        trade_balance_score=fairness_score,
        trade_balance_label=trade_balance_label,
        roster_impact=roster_impact,
        recommendation=recommendation,
        winning_side=winning_side,
        summary=summary,
        algorithm_verdict=algorithm_verdict,
        algorithm_action=algorithm_action,
        deterministic_reasons=deterministic_reasons,
        final_action=algorithm_action,
        final_verdict=algorithm_verdict,
        ai_verdict=None,
        ai_agreement=(
            "not_applicable"
            if payload.include_ai
            else None
        ),
        ai_confidence=None,
        ai_override_applied=False,
        recommendation_source="algorithm",
        final_verdict_source="algorithm",
        final_summary=summary,
    )

    if payload.include_ai:
        ai_analysis, ai_status = build_safe_trade_ai_analysis(
            database=database,
            payload=payload,
            response=response,
        )
        response.ai_analysis = ai_analysis
        response.ai_status = ai_status
        apply_trade_ai_final_decision(
            response=response,
            ai_analysis=ai_analysis,
        )

    return response


def algorithm_trade_action(
    winning_side: str,
) -> str:
    """Map numerical trade winner to a user-facing accept/reject action."""
    if winning_side == "TEAM_B":
        return "accept"

    if winning_side == "TEAM_A":
        return "reject"

    return "hold"


def apply_trade_ai_final_decision(
    *,
    response: TradeAnalyzeResponse,
    ai_analysis,
) -> None:
    """Resolve authoritative AI agreement and possible override."""
    resolved = resolve_trade_ai_decision(
        algorithm_verdict=response.algorithm_verdict,
        analysis=ai_analysis,
    )

    response.ai_verdict = resolved.ai_verdict
    response.ai_agreement = resolved.ai_agreement
    response.ai_confidence = resolved.ai_confidence
    response.ai_override_applied = (
        resolved.ai_override_applied
    )

    if ai_analysis is not None:
        ai_analysis.decision_metadata = (
            resolved.to_metadata()
        )

    if not resolved.ai_override_applied:
        response.final_action = response.algorithm_action
        response.final_verdict = response.algorithm_verdict
        response.recommendation_source = "algorithm"
        response.final_verdict_source = "algorithm"
        response.final_summary = response.summary
        return

    response.final_verdict = resolved.final_verdict
    response.final_action = (
        "accept"
        if resolved.final_verdict
        in {"ACCEPT", "LEAN_ACCEPT"}
        else "reject"
        if resolved.final_verdict
        in {"REJECT", "LEAN_REJECT"}
        else "hold"
    )
    response.recommendation_source = "ai_override"
    response.final_verdict_source = "ai_override"
    response.final_summary = (
        ai_analysis.result.summary
        if ai_analysis is not None
        else response.summary
    )


def build_safe_trade_ai_analysis(
    *,
    database: Session,
    payload: TradeAnalyzeRequest,
    response: TradeAnalyzeResponse,
):
    """Attach optional AI trade reasoning without changing trade math."""
    try:
        algorithm_analysis = {
            "value_difference": response.value_difference,
            "fairness_score": response.fairness_score,
            "trade_balance_score": response.trade_balance_score,
            "trade_balance_label": response.trade_balance_label,
            "recommendation": response.recommendation,
            "winning_side": response.winning_side,
            "summary": response.summary,
            "raw_value_sent": response.raw_value_sent,
            "raw_value_received": response.raw_value_received,
            "raw_value_delta": response.raw_value_delta,
            "raw_value_delta_percent": response.raw_value_delta_percent,
            "roster_impact": response.roster_impact.model_dump(),
            "algorithm_verdict": response.algorithm_verdict,
            "algorithm_action": response.algorithm_action,
            "deterministic_reasons": response.deterministic_reasons,
            "side_labels": {
                "team_a": "You Send",
                "team_b": "You Receive",
            },
            "team_a_total_value": (
                response.team_a.total_value
            ),
            "team_b_total_value": (
                response.team_b.total_value
            ),
            "team_a_players": [
                build_compact_trade_player(player_value)
                for player_value in response.team_a.players
            ],
            "team_b_players": [
                build_compact_trade_player(player_value)
                for player_value in response.team_b.players
            ],
        }

        service = AIAdvisorService(database)
        return (
            service.trade_analysis(
                giving_player_ids=payload.team_a_player_ids,
                receiving_player_ids=payload.team_b_player_ids,
                season=payload.season,
                week=payload.week,
                scoring_format=payload.scoring_format,
                league_id=payload.league_id or 0,
                algorithm_analysis=algorithm_analysis,
                team_context=payload.team_context,
            ),
            "available",
        )

    except Exception as exc:  # pragma: no cover - fallback path is environment-dependent.
        logger.warning(
            "Trade AI analysis unavailable: %s",
            exc,
        )
        return None, "unavailable"


def build_compact_trade_player(
    player_value,
) -> dict[str, object]:
    """Return only fields needed for trade AI reasoning."""
    player = player_value.player
    return {
        "player_id": player.player_id,
        "display_name": player.display_name,
        "position": player.position,
        "team": player.latest_team,
        "games_played": player.games_played,
        "fantasy_points_per_game": (
            player.fantasy_points_per_game
        ),
        "trade_value": player_value.trade_value,
        "base_value": player_value.base_value,
        "replacement_level": (
            player_value.replacement_level
        ),
        "value_over_replacement": (
            player_value.value_over_replacement
        ),
        "workload_bonus": (
            player_value.workload_bonus
        ),
        "elite_player_premium": (
            player_value.elite_player_premium
        ),
    }
