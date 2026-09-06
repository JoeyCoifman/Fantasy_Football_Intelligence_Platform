"""Read-only weekly projections and current availability."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
import requests
from sqlalchemy.orm import Session

from app.database import get_db
from services.weekly_projections import get_weekly_projections

router = APIRouter(prefix="/weekly-projections", tags=["Projections"])


@router.get("")
def weekly_projections(
    season: int = Query(default=2026, ge=2026, le=2026),
    week: int = Query(default=1, ge=1, le=18),
    scoring: Literal["ppr", "half_ppr", "standard"] = "ppr",
    database: Session = Depends(get_db),
):
    try:
        return get_weekly_projections(database, season, week, scoring)
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="Weekly projections or availability are temporarily unavailable.") from exc
