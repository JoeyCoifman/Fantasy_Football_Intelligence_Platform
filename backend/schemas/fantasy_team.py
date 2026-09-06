"""Pydantic schemas for manually managed fantasy teams."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ScoringFormat = Literal["standard", "half_ppr", "ppr"]
DraftType = Literal["snake", "linear"]


class FantasyLeagueCreate(BaseModel):
    """Payload for creating a fantasy league."""

    name: str = Field(min_length=1, max_length=150)
    season: int = Field(ge=1999, le=2100)
    provider: str = Field(default="manual", max_length=30)
    external_league_id: str | None = Field(default=None, max_length=120)
    scoring_format: ScoringFormat = "ppr"
    reception_points: float = Field(default=1.0, ge=0, le=3)
    passing_yards_per_point: float = Field(default=25.0, gt=0)
    passing_td_points: float = Field(default=4.0, ge=0, le=10)
    interception_points: float = Field(default=-2.0, ge=-10, le=0)
    rushing_yards_per_point: float = Field(default=10.0, gt=0)
    rushing_td_points: float = Field(default=6.0, ge=0, le=10)
    receiving_yards_per_point: float = Field(default=10.0, gt=0)
    receiving_td_points: float = Field(default=6.0, ge=0, le=10)
    team_count: int | None = Field(default=12, ge=1, le=32)
    qb_slots: int = Field(default=1, ge=0, le=4)
    rb_slots: int = Field(default=2, ge=0, le=6)
    wr_slots: int = Field(default=2, ge=0, le=6)
    te_slots: int = Field(default=1, ge=0, le=4)
    flex_slots: int = Field(default=1, ge=0, le=4)
    superflex_slots: int = Field(default=0, ge=0, le=3)
    dst_slots: int = Field(default=1, ge=0, le=3)
    bench_slots: int = Field(default=7, ge=0, le=20)
    ir_slots: int = Field(default=0, ge=0, le=10)
    draft_type: DraftType = "snake"
    draft_rounds: int = Field(default=15, ge=1, le=40)
    use_faab: bool = False
    faab_budget: int | None = Field(default=None, ge=0, le=10000)
    playoff_team_count: int | None = Field(default=None, ge=2, le=32)
    playoff_start_week: int | None = Field(default=None, ge=1, le=18)
    status: str = Field(default="active", max_length=30)

    @field_validator("name", "provider", "status")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Value cannot be blank.")
        return stripped_value

    @field_validator("provider")
    @classmethod
    def normalize_provider(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("external_league_id")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        return stripped_value or None


class FantasyLeagueUpdate(BaseModel):
    """Payload for updating allowed fantasy league fields."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    season: int | None = Field(default=None, ge=1999, le=2100)
    provider: str | None = Field(default=None, max_length=30)
    external_league_id: str | None = Field(default=None, max_length=120)
    scoring_format: ScoringFormat | None = None
    reception_points: float | None = Field(default=None, ge=0, le=3)
    passing_yards_per_point: float | None = Field(default=None, gt=0)
    passing_td_points: float | None = Field(default=None, ge=0, le=10)
    interception_points: float | None = Field(default=None, ge=-10, le=0)
    rushing_yards_per_point: float | None = Field(default=None, gt=0)
    rushing_td_points: float | None = Field(default=None, ge=0, le=10)
    receiving_yards_per_point: float | None = Field(default=None, gt=0)
    receiving_td_points: float | None = Field(default=None, ge=0, le=10)
    team_count: int | None = Field(default=None, ge=1, le=32)
    qb_slots: int | None = Field(default=None, ge=0)
    rb_slots: int | None = Field(default=None, ge=0)
    wr_slots: int | None = Field(default=None, ge=0)
    te_slots: int | None = Field(default=None, ge=0)
    flex_slots: int | None = Field(default=None, ge=0)
    superflex_slots: int | None = Field(default=None, ge=0)
    dst_slots: int | None = Field(default=None, ge=0)
    bench_slots: int | None = Field(default=None, ge=0)
    ir_slots: int | None = Field(default=None, ge=0)
    draft_type: DraftType | None = None
    draft_rounds: int | None = Field(default=None, ge=1, le=40)
    use_faab: bool | None = None
    faab_budget: int | None = Field(default=None, ge=0)
    playoff_team_count: int | None = Field(default=None, ge=2)
    playoff_start_week: int | None = Field(default=None, ge=1, le=18)
    status: str | None = Field(default=None, min_length=1, max_length=30)

    @field_validator("name", "provider", "status")
    @classmethod
    def strip_optional_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Value cannot be blank.")
        return stripped_value

    @field_validator("provider")
    @classmethod
    def normalize_optional_provider(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().lower()

    @field_validator("external_league_id")
    @classmethod
    def strip_optional_external_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        return stripped_value or None


class FantasyLeagueResponse(BaseModel):
    """Public fantasy league response."""

    id: int
    name: str
    season: int
    provider: str
    external_league_id: str | None
    scoring_format: str
    reception_points: float
    passing_yards_per_point: float
    passing_td_points: float
    interception_points: float
    rushing_yards_per_point: float
    rushing_td_points: float
    receiving_yards_per_point: float
    receiving_td_points: float
    team_count: int | None
    qb_slots: int
    rb_slots: int
    wr_slots: int
    te_slots: int
    flex_slots: int
    superflex_slots: int
    dst_slots: int
    bench_slots: int
    ir_slots: int
    draft_type: str
    draft_rounds: int
    use_faab: bool
    faab_budget: int | None
    playoff_team_count: int | None
    playoff_start_week: int | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FantasyTeamCreate(BaseModel):
    """Payload for creating a fantasy team."""

    league_id: int
    name: str = Field(min_length=1, max_length=150)
    draft_position: int | None = Field(default=None, ge=1, le=32)
    owner_name: str | None = Field(default=None, max_length=150)
    favorite_nfl_team: str | None = Field(default=None, max_length=5)
    external_team_id: str | None = Field(default=None, max_length=120)
    is_user_team: bool = True

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Team name cannot be blank.")
        return stripped_value

    @field_validator("owner_name", "external_team_id", "favorite_nfl_team")
    @classmethod
    def strip_optional_team_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        return stripped_value or None


class FantasyTeamUpdate(BaseModel):
    """Payload for updating allowed fantasy team fields."""

    league_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    draft_position: int | None = Field(default=None, ge=1, le=32)
    owner_name: str | None = Field(default=None, max_length=150)
    favorite_nfl_team: str | None = Field(default=None, max_length=5)
    external_team_id: str | None = Field(default=None, max_length=120)
    is_user_team: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Team name cannot be blank.")
        return stripped_value

    @field_validator("owner_name", "external_team_id", "favorite_nfl_team")
    @classmethod
    def strip_optional_update_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip()
        return stripped_value or None


class FantasyTeamResponse(BaseModel):
    """Public fantasy team response."""

    id: int
    league_id: int
    name: str
    draft_position: int | None = None
    owner_name: str | None
    favorite_nfl_team: str | None = None
    external_team_id: str | None
    is_user_team: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FantasyRosterPlayerCreate(BaseModel):
    """Payload for adding one roster player."""

    player_id: str = Field(min_length=1, max_length=30)
    roster_slot: str = Field(min_length=1, max_length=30)
    is_starter: bool

    @field_validator("player_id")
    @classmethod
    def normalize_player_id(cls, value: str) -> str:
        stripped_value = value.strip()
        if not stripped_value:
            raise ValueError("Player ID cannot be blank.")
        return stripped_value

    @field_validator("roster_slot")
    @classmethod
    def normalize_roster_slot(cls, value: str) -> str:
        stripped_value = value.strip().upper()
        if not stripped_value:
            raise ValueError("Roster slot cannot be blank.")
        return stripped_value


class FantasyRosterPlayerUpdate(BaseModel):
    """Payload for updating one roster player."""

    roster_slot: str | None = Field(default=None, min_length=1, max_length=30)
    is_starter: bool | None = None

    @field_validator("roster_slot")
    @classmethod
    def normalize_optional_roster_slot(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped_value = value.strip().upper()
        if not stripped_value:
            raise ValueError("Roster slot cannot be blank.")
        return stripped_value


class FantasyRosterPlayerResponse(BaseModel):
    """Roster player response with practical NFL player display fields."""

    id: int
    fantasy_team_id: int
    player_id: str
    roster_slot: str
    is_starter: bool
    acquired_at: datetime | None
    created_at: datetime
    updated_at: datetime
    display_name: str | None = None
    position: str | None = None
    latest_team: str | None = None
    headshot: str | None = None
    bye_week: int | None = None

    model_config = ConfigDict(from_attributes=True)


class FantasyTeamDetailResponse(BaseModel):
    """Fantasy team response including league, roster, and summary counts."""

    team: FantasyTeamResponse
    league: FantasyLeagueResponse
    roster: list[FantasyRosterPlayerResponse]
    total_players: int
    starter_count: int
    bench_count: int
    open_starter_slots: int
    position_counts: dict[str, int]
