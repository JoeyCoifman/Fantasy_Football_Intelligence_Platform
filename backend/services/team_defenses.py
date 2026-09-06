"""Synthetic player records for fantasy team defenses."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.player import Player
from models.team import Team


LEGACY_TEAM_ABBREVIATIONS = {"LA", "OAK", "SD", "STL"}


def parse_team_defense_id(player_id: str) -> str | None:
    normalized_id = player_id.strip().upper()
    if not normalized_id.startswith("TEAM-DEF-"):
        return None
    return normalized_id.removeprefix("TEAM-DEF-") or None


def get_or_create_team_defense_player(
    *, database: Session, player_id: str
) -> Player | None:
    """Return a persisted synthetic DST player for an active NFL team."""
    existing = database.get(Player, player_id)
    if existing is not None:
        return existing

    team_abbr = parse_team_defense_id(player_id)
    if team_abbr is None or team_abbr in LEGACY_TEAM_ABBREVIATIONS:
        return None
    team = database.get(Team, team_abbr)
    if team is None:
        return None

    player = Player(
        gsis_id=f"TEAM-DEF-{team.team_abbr}",
        display_name=f"{team.team_name} Defense",
        common_first_name=team.team_name,
        first_name=team.team_name,
        last_name="Defense",
        short_name=f"{team.team_abbr} DST",
        football_name=team.team_nick,
        position_group="DEF",
        position="DST",
        headshot=team.team_logo_espn or team.team_logo_squared,
        latest_team=team.team_abbr,
        status="ACT",
    )
    database.add(player)
    database.flush()
    return player


def ensure_active_team_defense_players(database: Session) -> list[Player]:
    """Ensure every current NFL team is represented in the player pool."""
    teams = list(
        database.scalars(
            select(Team)
            .where(Team.team_abbr.not_in(LEGACY_TEAM_ABBREVIATIONS))
            .order_by(Team.team_name.asc())
        ).all()
    )
    player_ids = [f"TEAM-DEF-{team.team_abbr}" for team in teams]
    existing = {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(Player.gsis_id.in_(player_ids))
        ).all()
    }
    for player_id in player_ids:
        if player_id not in existing:
            player = get_or_create_team_defense_player(
                database=database, player_id=player_id
            )
            if player is not None:
                existing[player_id] = player
    return [existing[player_id] for player_id in player_ids if player_id in existing]
