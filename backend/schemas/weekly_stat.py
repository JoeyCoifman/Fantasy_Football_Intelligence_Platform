"""Pydantic schemas for weekly fantasy statistics."""

from pydantic import BaseModel, ConfigDict, Field


class WeeklyFantasyStatResponse(BaseModel):
    """Public API representation of one player-game statistics record."""

    weekly_stat_id: int

    player_id: str
    game_id: str
    season: int
    week: int
    season_type: str

    team: str | None = None
    opponent_team: str | None = None
    position: str | None = None

    attempts: int | None = None
    completions: int | None = None
    passing_yards: float | None = None
    passing_tds: int | None = None
    passing_interceptions: int | None = None
    passing_air_yards: float | None = None
    passing_first_downs: int | None = None
    passing_epa: float | None = None
    passing_cpoe: float | None = None

    carries: int | None = None
    rushing_yards: float | None = None
    rushing_tds: int | None = None
    rushing_first_downs: int | None = None
    rushing_epa: float | None = None

    targets: int | None = None
    receptions: int | None = None
    receiving_yards: float | None = None
    receiving_tds: int | None = None
    receiving_air_yards: float | None = None
    receiving_yards_after_catch: float | None = None
    receiving_first_downs: int | None = None
    receiving_epa: float | None = None

    kicking_fg_made: int | None = None
    kicking_fg_attempts: int | None = None
    kicking_fg_missed: int | None = None
    kicking_fg_made_0_19: int | None = None
    kicking_fg_made_20_29: int | None = None
    kicking_fg_made_30_39: int | None = None
    kicking_fg_made_40_49: int | None = None
    kicking_fg_made_50_59: int | None = None
    kicking_fg_made_60_plus: int | None = None
    kicking_xp_made: int | None = None
    kicking_xp_attempts: int | None = None
    kicking_xp_missed: int | None = None

    target_share: float | None = None
    air_yards_share: float | None = None
    wopr: float | None = None

    fantasy_points: float | None = None
    fantasy_points_ppr: float | None = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedWeeklyStatsResponse(BaseModel):
    """Paginated collection of weekly fantasy statistics."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_records: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    records: list[WeeklyFantasyStatResponse]


class PlayerWeeklyStatsResponse(BaseModel):
    """Weekly statistical history for one player."""

    player_id: str
    season: int | None = None
    total_records: int = Field(ge=0)
    records: list[WeeklyFantasyStatResponse]
