"""Pydantic schemas for NFL player API responses."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class PlayerResponse(BaseModel):
    """Public API representation of an NFL player."""

    gsis_id: str
    display_name: str
    common_first_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    short_name: str | None = None
    football_name: str | None = None
    suffix: str | None = None

    birth_date: date | None = None
    position_group: str | None = None
    position: str | None = None
    height: str | None = None
    weight: int | None = None
    headshot: str | None = None

    college_name: str | None = None
    college_conference: str | None = None
    jersey_number: int | None = None

    rookie_season: int | None = None
    last_season: int | None = None
    latest_team: str | None = None
    bye_week: int | None = None
    status: str | None = None
    years_of_experience: int | None = None

    draft_year: int | None = None
    draft_round: int | None = None
    draft_pick: int | None = None
    draft_team: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedPlayersResponse(BaseModel):
    """Paginated collection of NFL players."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_players: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    players: list[PlayerResponse]
