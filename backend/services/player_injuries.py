"""Current provider-reported availability, separate from historical statistics."""

from datetime import date, datetime, timezone
from threading import Lock
import time

import requests

from services.weekly_projections import fetch_cached
from services.player_availability import (
    availability, build_player_index, enrich_player_ids, load_player_id_crosswalk,
    match_player_record, provider_text,
)

_lock = Lock()
_index: dict = {}
_checked_at: datetime | None = None
_retry_at = 0.0


def injury_index() -> tuple[dict, datetime | None]:
    global _index, _checked_at, _retry_at
    with _lock:
        if time.monotonic() < _retry_at:
            return _index, _checked_at
        try:
            players, checked = fetch_cached("https://api.sleeper.app/v1/players/nfl", 86400)
            if not isinstance(players, dict):
                raise ValueError("Invalid player feed")
            _index = build_player_index(enrich_player_ids(players, load_player_id_crosswalk()))
            _checked_at = checked
            _retry_at = time.monotonic() + 60
        except (requests.RequestException, ValueError):
            # Never report a cached healthy status as current after a failed refresh.
            _index, _checked_at = {}, None
            _retry_at = time.monotonic() + 60
        return _index, _checked_at


def injury_report(player: dict | None, checked_at: datetime | None) -> dict:
    status, label = availability(player or {})
    player = player or {}
    start = None
    try:
        start = date.fromisoformat(str(player.get("injury_start_date")))
    except ValueError:
        pass
    today = datetime.now(timezone.utc).date()
    if start and start > today:
        start = None
    return {
        "availability": status,
        "label": label,
        "body_part": provider_text(player.get("injury_body_part")),
        "notes": provider_text(player.get("injury_notes")),
        "practice": provider_text(player.get("practice_participation")),
        "practice_description": provider_text(player.get("practice_description")),
        "reported_since": start.isoformat() if start else None,
        "days_since_reported": (today - start).days if start else None,
        "return_timetable": None,
        "source": "Sleeper" if checked_at else None,
        "checked_at": checked_at.isoformat() if checked_at else None,
        "scope": "Current report, not historical or confirmed game-day availability",
    }


def get_player_injury(player_id: str, *, database=None) -> dict:
    player_id = player_id.strip()
    if player_id.startswith("TEAM-DEF-"):
        return injury_report(None, None)
    players, checked_at = injury_index()
    espn_id = None
    if database is not None:
        from models.player import Player
        player = database.get(Player, player_id)
        espn_id = player.espn_id if player is not None else None
    return injury_report(match_player_record(players, player_id, espn_id), checked_at)


def attach_player_injuries(players: list) -> None:
    if not players:
        return
    index, checked_at = injury_index()
    for player in players:
        if not player.gsis_id.strip().startswith("TEAM-DEF-"):
            record = match_player_record(index, player.gsis_id, getattr(player, "espn_id", None))
            player.injury = injury_report(record, checked_at)
