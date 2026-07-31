"""Pydantic schemas for NFL game API responses."""

from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field


class GameResponse(BaseModel):
    """Public API representation of one NFL game."""

    game_id: str
    season: int
    game_type: str
    week: int

    gameday: date | None = None
    weekday: str | None = None
    gametime: time | None = None

    away_team: str
    away_score: int | None = None
    home_team: str
    home_score: int | None = None

    location: str | None = None
    result: int | None = None
    total: int | None = None
    overtime: bool | None = None

    away_rest: int | None = None
    home_rest: int | None = None

    away_moneyline: float | None = None
    home_moneyline: float | None = None
    spread_line: float | None = None
    away_spread_odds: float | None = None
    home_spread_odds: float | None = None
    total_line: float | None = None
    under_odds: float | None = None
    over_odds: float | None = None

    div_game: bool | None = None
    roof: str | None = None
    surface: str | None = None
    temp: float | None = None
    wind: float | None = None

    away_qb_id: str | None = None
    home_qb_id: str | None = None
    away_qb_name: str | None = None
    home_qb_name: str | None = None

    away_coach: str | None = None
    home_coach: str | None = None
    referee: str | None = None
    stadium_id: str | None = None
    stadium: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedGamesResponse(BaseModel):
    """Paginated collection of NFL games."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_games: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    games: list[GameResponse]