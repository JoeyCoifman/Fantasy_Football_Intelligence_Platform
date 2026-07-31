"""Pydantic schemas for NFL team API responses."""

from pydantic import BaseModel, ConfigDict


class TeamResponse(BaseModel):
    """Public API representation of an NFL team."""

    team_abbr: str
    team_id: str | None = None
    team_name: str
    team_nick: str | None = None
    team_conf: str | None = None
    team_division: str | None = None
    team_color: str | None = None
    team_color2: str | None = None
    team_logo_espn: str | None = None
    team_wordmark: str | None = None
    team_logo_squared: str | None = None

    model_config = ConfigDict(from_attributes=True)