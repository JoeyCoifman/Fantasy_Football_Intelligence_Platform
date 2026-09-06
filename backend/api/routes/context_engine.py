"""API routes for Fantasy IQ contextual analytics."""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy.orm import Session

from app.database import get_db
from schemas.context_engine import (
    PlayerContextResponse,
)
from services.context_engine import (
    ContextService,
)


router = APIRouter(
    prefix="/context",
    tags=["Context Engine"],
)


@router.get(
    "/players/{player_id}",
    response_model=PlayerContextResponse,
)
def get_player_context(
    player_id: str,
    season: int = Query(
        ge=1999,
        le=2100,
    ),
    week: int = Query(
        ge=1,
        le=22,
    ),
    scoring_format: str = "ppr",
    database: Session = Depends(
        get_db
    ),
) -> PlayerContextResponse:
    """Return contextual fantasy information for one player."""

    service = ContextService(
        database
    )

    try:
        return service.get_player_context(
            player_id=player_id,
            season=season,
            week=week,
            scoring_format=scoring_format,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc