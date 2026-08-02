"""Pydantic schemas for NFL play-by-play responses."""

from pydantic import BaseModel, ConfigDict


class PlayResponse(BaseModel):
    """One play from an NFL game."""

    model_config = ConfigDict(from_attributes=True)

    play_record_id: int
    game_id: str
    play_id: int
    season: int
    week: int | None

    quarter: int | None
    game_clock: str | None
    description: str | None
    play_type: str | None

    possession_team: str | None
    defensive_team: str | None

    down: int | None
    yards_to_go: int | None
    yardline_100: float | None
    yards_gained: float | None

    first_down: bool
    touchdown: bool

    passer_player_id: str | None
    passer_player_name: str | None
    receiver_player_id: str | None
    receiver_player_name: str | None
    rusher_player_id: str | None
    rusher_player_name: str | None
    touchdown_player_name: str | None

    field_goal_result: str | None
    extra_point_result: str | None
    two_point_conversion_result: str | None

    interception: bool
    interception_player_name: str | None
    fumble_lost: bool
    sack: bool
    sack_player_name: str | None

    penalty: bool
    penalty_team: str | None
    penalty_player_name: str | None
    penalty_yards: float | None

    home_score: int | None
    away_score: int | None

    epa: float | None
    wpa: float | None

    drive_number: int | None
    drive_result: str | None
    drive_ended_with_score: bool


class GamePlaysResponse(BaseModel):
    """Ordered play-by-play records for one game."""

    game_id: str
    total_plays: int
    plays: list[PlayResponse]


class ScoringPlayResponse(BaseModel):
    """One play that changed the score."""

    play_id: int
    quarter: int | None
    game_clock: str | None

    scoring_team: str | None
    description: str | None
    play_type: str | None

    touchdown: bool
    touchdown_player_name: str | None
    field_goal_result: str | None
    extra_point_result: str | None
    two_point_conversion_result: str | None

    away_score: int | None
    home_score: int | None


class GameScoringSummaryResponse(BaseModel):
    """All scoring plays for one game."""

    game_id: str
    total_scoring_plays: int
    scoring_plays: list[ScoringPlayResponse]


class KeyPlayResponse(BaseModel):
    """One high-impact play."""

    play_id: int
    quarter: int | None
    game_clock: str | None

    possession_team: str | None
    description: str | None
    play_type: str | None

    epa: float | None
    wpa: float | None

    touchdown: bool
    interception: bool
    fumble_lost: bool
    sack: bool

    away_score: int | None
    home_score: int | None


class GameKeyPlaysResponse(BaseModel):
    """High-impact plays for one game."""

    game_id: str
    total_key_plays: int
    key_plays: list[KeyPlayResponse]


class GamePlayerLeaderResponse(BaseModel):
    """One player's calculated production in a game."""

    player_id: str
    player_name: str
    team: str | None
    headshot: str | None = None
    position: str | None = None

    passing_attempts: int
    passing_completions: int
    passing_yards: float
    passing_touchdowns: int
    interceptions: int

    carries: int
    rushing_yards: float
    rushing_touchdowns: int

    targets: int
    receptions: int
    receiving_yards: float
    receiving_touchdowns: int

    fantasy_points_ppr: float


class GameLeadersResponse(BaseModel):
    """Calculated player leaders for one game."""

    game_id: str
    passing_leaders: list[GamePlayerLeaderResponse]
    rushing_leaders: list[GamePlayerLeaderResponse]
    receiving_leaders: list[GamePlayerLeaderResponse]
    fantasy_leaders: list[GamePlayerLeaderResponse]
