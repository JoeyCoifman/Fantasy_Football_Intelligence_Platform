"""Shared provider identity matching and availability classification."""

import logging
from threading import Lock
import time

import nflreadpy as nfl

from Data_Pipeline.certificates import configure_requests_ca_bundle

_crosswalk: list[dict] = []
_refresh_at = 0.0
_crosswalk_lock = Lock()


def load_player_id_crosswalk() -> list[dict]:
    global _crosswalk, _refresh_at
    with _crosswalk_lock:
        if time.monotonic() < _refresh_at:
            return _crosswalk
        try:
            configure_requests_ca_bundle()
            frame = nfl.load_ff_playerids()
            rows = frame.select("sleeper_id", "gsis_id", "espn_id").to_dicts()
        except Exception:
            # Optional upstream mapping failures must not hide direct-ID reports.
            logging.getLogger(__name__).warning("Player ID crosswalk unavailable; using known IDs")
            _refresh_at = time.monotonic() + 300
            return _crosswalk
        _crosswalk = rows
        _refresh_at = time.monotonic() + 86400
        return _crosswalk


def enrich_player_ids(players: dict, crosswalk: list[dict]) -> dict:
    mappings = {}
    conflicts = set()
    for row in crosswalk:
        sid = provider_text(row.get("sleeper_id"))
        if not sid:
            continue
        ids = {field: provider_text(row.get(field)) for field in ("gsis_id", "espn_id")}
        if sid in mappings and mappings[sid] != ids:
            conflicts.add(sid)
        mappings[sid] = ids
    result = {}
    for sid, player in players.items():
        if not isinstance(player, dict):
            continue
        mapping = mappings.get(provider_text(sid), {}) if provider_text(sid) not in conflicts else {}
        result[sid] = {**player, **{
            field: value for field, value in mapping.items()
            if value and not provider_text(player.get(field))
        }}
    return result


def provider_text(value) -> str | None:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    text = str(value).strip()
    return None if text.lower() in {"", "na", "n/a", "none", "null", "unknown", "-"} else text


def build_player_index(players: dict) -> dict:
    index = {}
    ambiguous = set()
    for player in players.values():
        if not isinstance(player, dict) or str(player.get("full_name") or "").strip().lower() == "duplicate player":
            continue
        for field in ("gsis_id", "espn_id"):
            value = provider_text(player.get(field))
            if not value:
                continue
            key = (field, value)
            if key in index:
                ambiguous.add(key)
            index[key] = player
    # A shared identifier must never silently select the last player's injury.
    return {key: player for key, player in index.items() if key not in ambiguous}


def match_player_record(index: dict, gsis_id, espn_id=None) -> dict | None:
    espn = provider_text(espn_id)
    if espn:
        match = index.get(("espn_id", espn))
        if match is not None:
            return match
    match = index.get(("gsis_id", provider_text(gsis_id)))
    if match is not None and espn and provider_text(match.get("espn_id")) not in {None, espn}:
        return None
    return match


def availability(player: dict) -> tuple[str, str]:
    injury = provider_text(player.get("injury_status")) or ""
    roster = provider_text(player.get("status")) or ""
    unavailable = {
        "out": "Out", "ir": "Injured reserve", "injured reserve": "Injured reserve",
        "pup": "Physically unable to perform", "physically unable to perform": "Physically unable to perform",
        "sus": "Suspended", "suspended": "Suspended", "inactive": "Inactive",
        "retired": "Retired", "nfi": "Non-football injury", "non football injury": "Non-football injury",
        "non-football injury": "Non-football injury",
    }
    for designation in (injury, roster):
        if designation.lower() in unavailable:
            return "not_playing", unavailable[designation.lower()]
    if injury.lower() in {"questionable", "doubtful"}:
        return "injured", injury.capitalize()
    if any(provider_text(player.get(field)) for field in ("injury_body_part", "injury_notes")):
        return "injured", "Injury reported"
    practice = (provider_text(player.get("practice_participation")) or "").lower()
    if practice in {"dnp", "limited", "lp", "out", "did not participate"}:
        return "unknown", "Practice limited / unavailable"
    if injury:
        return "unknown", "Availability designation unconfirmed"
    if roster.lower() == "active" and provider_text(player.get("team")) and player.get("active") is not False:
        return "no_injury_reported", "No injury reported"
    return "unknown", "Status unknown"
