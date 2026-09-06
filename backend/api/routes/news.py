"""Current news endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from schemas.news import NewsDigestResponse
from services.news_service import get_news_digest


router = APIRouter(
    prefix="/news",
    tags=["News"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@router.get(
    "/digest",
    response_model=NewsDigestResponse,
)
def read_news_digest(
    database: DatabaseSession,
) -> NewsDigestResponse:
    """Return current NFL headlines and an optional AI digest."""

    return get_news_digest(database)
