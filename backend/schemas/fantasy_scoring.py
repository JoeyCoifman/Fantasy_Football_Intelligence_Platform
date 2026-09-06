"""Pydantic schemas for native Fantasy IQ scoring results."""

from pydantic import BaseModel, Field


class FantasyScoreCategoryBreakdown(BaseModel):
    """Point contribution for one fantasy scoring category."""

    points: float
    components: dict[str, float] = Field(default_factory=dict)
    supported: bool = True
    message: str | None = None


class FantasyScoreBreakdown(BaseModel):
    """Category-level score details for one player-week."""

    passing: FantasyScoreCategoryBreakdown
    rushing: FantasyScoreCategoryBreakdown
    receiving: FantasyScoreCategoryBreakdown
    kicking: FantasyScoreCategoryBreakdown
    dst: FantasyScoreCategoryBreakdown


class FantasyPlayerWeekScore(BaseModel):
    """Native Fantasy IQ score for one player in one NFL week."""

    league_id: int
    player_id: str
    season: int
    week: int
    total_points: float
    stat_available: bool
    source_weekly_stat_ids: list[int] = Field(default_factory=list)
    stored_fantasy_points: float | None = None
    stored_fantasy_points_ppr: float | None = None
    breakdown: FantasyScoreBreakdown
    warnings: list[str] = Field(default_factory=list)
