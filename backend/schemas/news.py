"""Schemas for the Fantasy IQ news digest."""

from datetime import datetime

from pydantic import BaseModel, HttpUrl

from schemas.ai_advisor import AIAdvisorResponse


class NewsItem(BaseModel):
    """One fetched NFL or fantasy-football headline."""

    title: str
    link: HttpUrl | str
    source: str
    published_at: str | None = None
    summary: str | None = None


class NewsDigestResponse(BaseModel):
    """Current headlines plus optional AI digest."""

    items: list[NewsItem]
    ai_digest: AIAdvisorResponse | None = None
    ai_status: str
    fetched_at: datetime
    cache_ttl_seconds: int
