"""Weekly Sleeper projections, kept separate from actual stats and season averages."""

from datetime import datetime, timezone
import math
from threading import Lock
import time

import requests
from sqlalchemy import or_, select

from Data_Pipeline.certificates import configure_requests_ca_bundle
from models.game import Game
from models.player import Player
from services.player_availability import (
    availability, build_player_index, enrich_player_ids, load_player_id_crosswalk,
    match_player_record, provider_text,
)


_cache: dict[str, tuple[float, datetime, object]] = {}
_lock = Lock()
POSITIONS = {"QB", "RB", "WR", "TE", "K", "DEF"}
TEAM_ALIASES = {"LAR": "LA", "WSH": "WAS"}


def fetch_cached(url: str, ttl: int):
    # Serialize cache misses so concurrent page requests do not duplicate downloads.
    with _lock:
        cached = _cache.get(url)
        if cached and time.monotonic() - cached[0] < ttl:
            return cached[2], cached[1]
        configure_requests_ca_bundle()
        response = requests.get(url, timeout=(5, 25))
        response.raise_for_status()
        data = response.json()
        fetched = datetime.now(timezone.utc)
        _cache[url] = (time.monotonic(), fetched, data)
        return data, fetched


def numeric(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return round(value, 2)
    return None


def projection_index(rows: list, season: int, week: int) -> dict:
    result = {}
    for row in rows:
        if str(row.get("season")) != str(season) or row.get("week") != week or row.get("season_type") != "regular":
            continue
        if row.get("category") != "proj" or row.get("company") != "rotowire":
            continue
        # Some rows contain only ADP sentinel values, not a game projection.
        if not any(numeric(row.get("stats", {}).get(k)) is not None for k in ("pts_ppr", "pts_half_ppr", "pts_std")):
            continue
        key = str(row.get("player_id"))
        if key not in result or (row.get("updated_at") or 0) > (result[key].get("updated_at") or 0):
            result[key] = row
    return result


def get_weekly_projections(database, season: int, week: int, scoring: str) -> dict:
    players, players_checked = fetch_cached("https://api.sleeper.app/v1/players/nfl", 86400)
    rows, projections_checked = fetch_cached(
        f"https://api.sleeper.com/projections/nfl/{season}/{week}?season_type=regular", 3600
    )
    if not isinstance(players, dict) or not isinstance(rows, list):
        raise ValueError("Unexpected projection provider response")
    players = {sid: p for sid, p in players.items() if isinstance(p, dict) and str(p.get("full_name") or "").strip().lower() != "duplicate player"}
    players = enrich_player_ids(players, load_player_id_crosswalk())
    projections = projection_index(rows, season, week)
    games = list(database.scalars(select(Game).where(Game.season == season, Game.week == week, Game.game_type == "REG")))
    season_teams = set(database.scalars(select(Game.home_team).where(Game.season == season, Game.game_type == "REG")).all())
    opponents = {}
    for game in games:
        opponents[game.home_team] = (game.away_team, game.game_id, game.gameday)
        opponents[game.away_team] = (game.home_team, game.game_id, game.gameday)
    ids = {provider_text(p.get("gsis_id")) for p in players.values()} - {None}
    espn_ids = {provider_text(p.get("espn_id")) for p in players.values()} - {None}
    index = build_player_index(players)
    local = {}
    for canonical in database.scalars(select(Player).where(or_(Player.gsis_id.in_(ids), Player.espn_id.in_(espn_ids)))):
        record = match_player_record(index, canonical.gsis_id, canonical.espn_id)
        if record is not None:
            key = id(record)
            local[key] = canonical if key not in local else None
    output = []
    key = {"ppr": "pts_ppr", "half_ppr": "pts_half_ppr", "standard": "pts_std"}[scoring]
    for sid, player in players.items():
        if player.get("position") not in POSITIONS or not player.get("team"):
            continue
        if player.get("active") is False and availability(player)[0] not in {"injured", "not_playing"}:
            continue
        team = TEAM_ALIASES.get(player["team"], player["team"])
        projection = projections.get(sid, {})
        game = opponents.get(team)
        # Reject mismatched teams/opponents instead of attaching another game's estimate.
        projection_team = TEAM_ALIASES.get(projection.get("team"), projection.get("team"))
        projection_opponent = TEAM_ALIASES.get(projection.get("opponent"), projection.get("opponent"))
        if not game or projection_team != team or projection_opponent != game[0]:
            projection = {}
        status, label = availability(player)
        canonical = local.get(id(player))
        output.append({
            "sleeper_id": sid, "player_id": canonical.gsis_id if canonical else None,
            "name": player.get("full_name") or " ".join(filter(None, [player.get("first_name"), player.get("last_name")])),
            "position": "DST" if player["position"] == "DEF" else player["position"],
            "team": team, "headshot": canonical.headshot if canonical else None,
            "opponent": game[0] if game else None, "game_id": game[1] if game else None,
            "game_date": game[2] if game else None,
            "game_status": "scheduled" if game else "bye" if games and team in season_teams else "unavailable",
            "projected_points": numeric(projection.get("stats", {}).get(key)),
            "projection_updated_at": datetime.fromtimestamp(projection["updated_at"] / 1000, timezone.utc) if projection.get("updated_at") else None,
            "availability": status, "availability_label": label,
            "injury_body_part": provider_text(player.get("injury_body_part")),
            "practice": provider_text(player.get("practice_participation")),
        })
    output.sort(key=lambda p: (p["projected_points"] is None, -(p["projected_points"] or 0), p["name"]))
    return {"season": season, "week": week, "scoring": scoring, "source": "Sleeper / RotoWire",
            "players_checked_at": players_checked, "projections_checked_at": projections_checked,
            "players": output}
