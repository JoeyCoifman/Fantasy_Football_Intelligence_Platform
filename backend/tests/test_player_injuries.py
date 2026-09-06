from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import requests

from services import player_injuries as injuries


@pytest.fixture(autouse=True)
def isolated_feed(monkeypatch):
    monkeypatch.setattr(injuries, "load_player_id_crosswalk", lambda: [])
    monkeypatch.setattr(injuries, "_index", {})
    monkeypatch.setattr(injuries, "_checked_at", None)
    monkeypatch.setattr(injuries, "_retry_at", 0)
    monkeypatch.setattr(injuries, "fetch_cached", lambda *args: ({}, datetime.now(timezone.utc)))


@pytest.mark.parametrize("raw, expected", [
    ({"injury_status": "Out"}, "not_playing"),
    ({"injury_status": "IR", "injury_body_part": "Knee - ACL"}, "not_playing"),
    ({"injury_status": "Questionable"}, "injured"),
    ({"status": "Active", "team": "BUF"}, "no_injury_reported"),
    (None, "unknown"),
])
def test_status(raw, expected):
    report = injuries.injury_report(raw, None)
    assert report["availability"] == expected
    assert report["return_timetable"] is None


def test_reported_duration_is_not_recovery_estimate():
    start = datetime.now(timezone.utc).date() - timedelta(days=7)
    report = injuries.injury_report({"injury_status": "Out", "injury_start_date": str(start),
                                     "injury_body_part": "Ankle", "injury_notes": "Surgery"}, None)
    assert report["days_since_reported"] == 7
    assert report["notes"] == "Surgery"
    assert report["return_timetable"] is None


@pytest.mark.parametrize("start", [None, "invalid", "2099-01-01"])
def test_bad_dates_are_unknown(start):
    assert injuries.injury_report({"injury_start_date": start}, None)["reported_since"] is None


def test_failure_clears_old_status_and_backs_off(monkeypatch):
    fetch = MagicMock(side_effect=requests.Timeout)
    monkeypatch.setattr(injuries, "fetch_cached", fetch)
    monkeypatch.setattr(injuries, "_index", {"id": {"status": "Active", "team": "BUF"}})
    assert injuries.get_player_injury("id")["availability"] == "unknown"
    injuries.get_player_injury("id")
    fetch.assert_called_once()


def test_batch_matches_only_gsis_id_and_skips_defenses(monkeypatch):
    checked = datetime.now(timezone.utc)
    monkeypatch.setattr(injuries, "fetch_cached", lambda *args: ({
        "sleeper-id": {"gsis_id": "gsis-id", "injury_status": "Out"},
    }, checked))
    players = [SimpleNamespace(gsis_id=i) for i in ["gsis-id", "missing", "TEAM-DEF-BUF"]]
    injuries.attach_player_injuries(players)
    assert players[0].injury["availability"] == "not_playing"
    assert players[1].injury["availability"] == "unknown"
    assert not hasattr(players[2], "injury")


def test_ai_compact_context_includes_injury_evidence(monkeypatch):
    from services.ai_advisor.advisor_service import AIAdvisorService
    from services.ai_advisor import advisor_service

    report = injuries.injury_report({"injury_status": "Out", "injury_body_part": "Ankle"}, None)
    monkeypatch.setattr(advisor_service, "get_player_injury", lambda player_id, **kwargs: report)
    service = object.__new__(AIAdvisorService)
    service.database = MagicMock()
    service.context = MagicMock()
    service._compact_projection_context = lambda **kwargs: {}
    evidence = service._compact_player_context(player_id="id", season=2026, week=1, scoring_format="ppr")
    assert evidence["current_injury"] == report


def test_jacobs_whitespace_id_matches_profile_and_ai(monkeypatch):
    checked = datetime.now(timezone.utc)
    monkeypatch.setattr(injuries, "fetch_cached", lambda *args: ({
        "5850": {"gsis_id": " 00-0035700", "full_name": "Josh Jacobs",
                 "status": "Active", "team": "GB", "injury_status": "NA",
                 "injury_body_part": "Groin"},
    }, checked))
    player = SimpleNamespace(gsis_id="00-0035700")
    injuries.attach_player_injuries([player])
    assert player.injury["availability"] == "injured"
    assert player.injury["label"] == "Injury reported"
    assert player.injury["body_part"] == "Groin"
    assert injuries.get_player_injury("00-0035700") == player.injury
    assert injuries.get_player_injury(" 00-0035700 ") == player.injury
