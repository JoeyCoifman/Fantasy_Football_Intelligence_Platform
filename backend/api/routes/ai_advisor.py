"""Fantasy IQ AI Advisor API."""

from urllib.error import URLError
from urllib.request import urlopen

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from schemas.ai_advisor import (
    AIDraftAnalysisRequest,
    AIAdvisorResponse,
    AIPlayerAnalysisRequest,
    AITradeAnalysisRequest,
)
from services.ai_advisor import (
    AIAdvisorService,
)


router = APIRouter(
    prefix="/ai-advisor",
    tags=["AI Advisor"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "/status",
)
def ai_status(
    database: Session = Depends(
        get_db
    ),
):
    service = AIAdvisorService(
        database
    )

    status = "ready"

    if service.provider.name == "ollama":
        try:
            with urlopen(  # nosec B310 - provider validates the base URL.
                f"{service.provider.base_url}/api/tags",
                timeout=2,
            ):
                status = "ready"
        except (OSError, URLError):
            status = "unavailable"

    return {
        "provider": (
            service.provider.name
        ),
        "model": getattr(
            service.provider,
            "model",
            None,
        ),
        "status": status,
    }


@router.post(
    "/player-analysis",
    response_model=AIAdvisorResponse,
)
def analyze_player(
    payload: AIPlayerAnalysisRequest,
    database: Session = Depends(
        get_db
    ),
):
    service = AIAdvisorService(
        database
    )

    return service.player_analysis(
        player_id=payload.player_id,
        season=payload.season,
        week=payload.week,
        scoring_format=(
            payload.scoring_format
        ),
    )


@router.post(
    "/draft",
    response_model=AIAdvisorResponse,
)
def analyze_draft(
    payload: AIDraftAnalysisRequest,
    database: Session = Depends(
        get_db
    ),
):
    if not payload.is_user_turn:
        raise HTTPException(
            status_code=409,
            detail=(
                "Draft AI analysis only runs when it is your pick."
            ),
        )

    service = AIAdvisorService(
        database
    )

    return service.draft_analysis(
        candidate_player_ids=(
            payload.candidate_player_ids
        ),
        season=payload.season,
        week=payload.week,
        scoring_format=(
            payload.scoring_format
        ),
        league_id=payload.league_id,
        algorithm_recommendation=(
            payload.algorithm_recommendation
        ),
        team_context=(
            payload.team_context
        ),
    )


@router.post(
    "/trade",
    response_model=AIAdvisorResponse,
)
def analyze_trade(
    payload: AITradeAnalysisRequest,
    database: Session = Depends(
        get_db
    ),
):
    service = AIAdvisorService(
        database
    )

    return service.trade_analysis(
        giving_player_ids=(
            payload.giving_player_ids
        ),
        receiving_player_ids=(
            payload.receiving_player_ids
        ),
        season=payload.season,
        week=payload.week,
        scoring_format=(
            payload.scoring_format
        ),
        league_id=payload.league_id,
        algorithm_analysis=(
            payload.algorithm_analysis
        ),
        team_context=(
            payload.team_context
        ),
    )
