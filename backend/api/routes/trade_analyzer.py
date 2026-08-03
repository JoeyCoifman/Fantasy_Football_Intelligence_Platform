"""FastAPI routes for trade analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import require_player
from app.database import get_db
from schemas.trade_analyzer import (
    TradeAnalyzeRequest,
    TradeAnalyzeResponse,
)
from services.trade_value import (
    build_replacement_levels,
    build_trade_player_value,
    build_trade_side_result,
    build_trade_summary,
    calculate_fairness_score,
    determine_recommendation,
)


router = APIRouter(
    prefix="/trade-analyzer",
    tags=["Trade Analyzer"],
)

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

    replacement_levels = build_replacement_levels(
        database=database,
        season=payload.season,
        season_type=payload.season_type,
        scoring_format=payload.scoring_format,
    )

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

    fairness_score = calculate_fairness_score(
        team_a_value,
        team_b_value,
    )

    recommendation, winning_side = (
        determine_recommendation(
            value_difference=value_difference,
            larger_total=max(
                team_a_value,
                team_b_value,
            ),
        )
    )

    summary = build_trade_summary(
        team_a_value=team_a_value,
        team_b_value=team_b_value,
        fairness_score=fairness_score,
        recommendation=recommendation,
    )

    return TradeAnalyzeResponse(
        season=payload.season,
        season_type=payload.season_type,
        scoring_format=payload.scoring_format,
        replacement_levels=replacement_levels,
        team_a=team_a_result,
        team_b=team_b_result,
        value_difference=value_difference,
        fairness_score=fairness_score,
        recommendation=recommendation,
        winning_side=winning_side,
        summary=summary,
    )