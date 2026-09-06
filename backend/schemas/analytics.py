"""Pydantic schemas for fantasy analytics API responses."""

from pydantic import BaseModel, Field


class FantasyLeaderboardEntry(BaseModel):
    """Season fantasy leaderboard row."""

    rank: int = Field(ge=1)
    player_id: str
    display_name: str
    headshot: str | None = None
    position: str | None = None
    team: str | None = None
    bye_week: int | None = None
    games_played: int = Field(ge=0)
    total_fantasy_points: float
    fantasy_points_per_game: float


class PassingLeaderboardEntry(BaseModel):
    """Season passing leaderboard row."""

    rank: int = Field(ge=1)
    player_id: str
    display_name: str
    headshot: str | None = None
    position: str | None = None
    team: str | None = None
    bye_week: int | None = None
    games_played: int = Field(ge=0)
    attempts: int = Field(ge=0)
    completions: int = Field(ge=0)
    passing_yards: float
    passing_tds: int = Field(ge=0)
    passing_interceptions: int = Field(ge=0)
    completion_percentage: float | None = None
    passing_fantasy_points: float | None = None


class RushingLeaderboardEntry(BaseModel):
    """Season rushing leaderboard row."""

    rank: int = Field(ge=1)
    player_id: str
    display_name: str
    headshot: str | None = None
    position: str | None = None
    team: str | None = None
    bye_week: int | None = None
    games_played: int = Field(ge=0)
    carries: int = Field(ge=0)
    rushing_yards: float
    rushing_tds: int = Field(ge=0)
    yards_per_carry: float | None = None


class ReceivingLeaderboardEntry(BaseModel):
    """Season receiving leaderboard row."""

    rank: int = Field(ge=1)
    player_id: str
    display_name: str
    headshot: str | None = None
    position: str | None = None
    team: str | None = None
    bye_week: int | None = None
    games_played: int = Field(ge=0)
    targets: int = Field(ge=0)
    receptions: int = Field(ge=0)
    receiving_yards: float
    receiving_tds: int = Field(ge=0)
    catch_percentage: float | None = None
    yards_per_reception: float | None = None


class WeeklyLeaderboardEntry(BaseModel):
    """Ranked weekly player fantasy performance."""

    rank: int = Field(ge=1)
    player_id: str
    display_name: str
    headshot: str | None = None
    position: str | None = None
    team: str | None = None
    bye_week: int | None = None
    opponent_team: str | None = None
    season: int
    week: int
    season_type: str
    fantasy_points: float
    passing_yards: float
    passing_tds: int
    rushing_yards: float
    rushing_tds: int
    receptions: int
    receiving_yards: float
    receiving_tds: int


class PlayerSeasonSummary(BaseModel):
    """One player's aggregated fantasy season."""

    player_id: str
    display_name: str
    position: str | None = None
    latest_team: str | None = None
    bye_week: int | None = None
    teams: list[str]
    season: int
    season_type: str | None = None
    scoring_format: str
    games_played: int = Field(ge=0)
    attempts: int = Field(ge=0)
    completions: int = Field(ge=0)
    passing_yards: float
    passing_tds: int = Field(ge=0)
    passing_interceptions: int = Field(ge=0)
    carries: int = Field(ge=0)
    rushing_yards: float
    rushing_tds: int = Field(ge=0)
    targets: int = Field(ge=0)
    receptions: int = Field(ge=0)
    receiving_yards: float
    receiving_tds: int = Field(ge=0)
    total_fantasy_points: float
    fantasy_points_per_game: float


class PlayerComparisonResponse(BaseModel):
    """Two player season summaries and player-one minus player-two deltas."""

    season: int
    season_type: str | None = None
    scoring_format: str
    player_1: PlayerSeasonSummary
    player_2: PlayerSeasonSummary
    differences: dict[str, float | int]


class TeamFantasyTotals(BaseModel):
    """Aggregated team fantasy production."""

    team: str
    season: int
    season_type: str | None = None
    player_games: int = Field(ge=0)
    total_fantasy_points: float
    total_fantasy_points_ppr: float
    attempts: int = Field(ge=0)
    completions: int = Field(ge=0)
    passing_yards: float
    passing_tds: int = Field(ge=0)
    passing_interceptions: int = Field(ge=0)
    carries: int = Field(ge=0)
    rushing_yards: float
    rushing_tds: int = Field(ge=0)
    targets: int = Field(ge=0)
    receptions: int = Field(ge=0)
    receiving_yards: float
    receiving_tds: int = Field(ge=0)


class TeamFantasySummaryResponse(BaseModel):
    """Team-level fantasy summary with top player leaders."""

    team: str
    season: int
    season_type: str | None = None
    totals: TeamFantasyTotals
    top_fantasy_scorers: list[FantasyLeaderboardEntry]
    passing_leaders: list[PassingLeaderboardEntry]
    rushing_leaders: list[RushingLeaderboardEntry]
    receiving_leaders: list[ReceivingLeaderboardEntry]
