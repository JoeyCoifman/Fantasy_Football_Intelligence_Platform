from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from services.player_availability import availability, build_player_index, enrich_player_ids, match_player_record
from services import player_injuries as injuries


@pytest.mark.parametrize("status", ["Sus", " suspended ", "IR", "PUP", "Out", "NFI"])
def test_unavailable_codes_are_not_generic_injuries(status):
    assert availability({"injury_status": status})[0] == "not_playing"


@pytest.mark.parametrize("field", ["injury_body_part", "injury_notes"])
def test_injury_details_are_evidence_without_designation(field):
    assert availability({"injury_status": "NA", field: "Knee"}) == ("injured", "Injury reported")


@pytest.mark.parametrize("value", ["NA", " N/A ", "null", " ", None])
def test_placeholder_body_parts_are_not_injuries(value):
    assert availability({"status": "Active", "team": "BUF", "injury_body_part": value})[0] == "no_injury_reported"


@pytest.mark.parametrize("practice", ["DNP", " lp ", "Limited", "Out"])
def test_practice_absence_alone_does_not_diagnose_injury(practice):
    assert availability({"status": "Active", "team": "BUF", "practice_participation": practice})[0] == "unknown"


def test_unrecognized_designation_and_inactive_flag_are_not_healthy():
    for extra in [{"injury_status": "DNR"}, {"active": False}]:
        assert availability({"status": "Active", "team": "BUF", **extra})[0] == "unknown"


def test_all_batch_players_match_normalized_ids():
    records = {str(i): {"gsis_id": f" \t00-{i:07d}\n", "injury_body_part": "Knee"} for i in range(1000)}
    index = build_player_index(records)
    for i in range(1000):
        assert match_player_record(index, f"00-{i:07d}") is records[str(i)]


def test_duplicates_are_excluded_and_conflicting_ids_are_ambiguous():
    real = {"full_name": "Real Player", "gsis_id": "id", "espn_id": 123}
    duplicate = {"full_name": "Duplicate Player", "gsis_id": "id", "espn_id": 123}
    other = {"full_name": "Another Player", "gsis_id": "id", "espn_id": 456}
    assert match_player_record(build_player_index({"a": duplicate, "b": real}), "id") is real
    for rows in ({"a": real, "b": other}, {"b": other, "a": real}):
        index = build_player_index(rows)
        assert match_player_record(index, "id") is None
        assert match_player_record(index, "id", "123") is real
        assert match_player_record(index, "id", 456) is other


def test_no_name_matching_or_conflicting_espn_fallback():
    index = build_player_index({"a": {"full_name": "Common Name", "gsis_id": "id", "espn_id": 123}})
    assert match_player_record(index, "missing") is None
    assert match_player_record(index, "id", 456) is None
    assert build_player_index({"bad": None, "empty": {"gsis_id": " NA "}}) == {}


def test_profile_and_ai_use_same_espn_fallback(monkeypatch):
    source = {"espn_id": 123, "injury_status": "Questionable", "injury_body_part": "Ankle"}
    monkeypatch.setattr(injuries, "injury_index", lambda: (build_player_index({"a": source}), datetime.now(timezone.utc)))
    player = SimpleNamespace(gsis_id="local-id", espn_id=" 123 ")
    injuries.attach_player_injuries([player])
    database = MagicMock()
    database.get.return_value = player
    ai_report = injuries.get_player_injury("local-id", database=database)
    assert ai_report["availability"] == player.injury["availability"] == "injured"
    assert ai_report["body_part"] == player.injury["body_part"] == "Ankle"


@pytest.mark.parametrize("use_crosswalk", [False, True])
def test_projection_matches_missing_gsis_via_espn(monkeypatch, use_crosswalk):
    from services import weekly_projections as projections
    monkeypatch.setattr(projections, "load_player_id_crosswalk", lambda: [{"sleeper_id": "a", "espn_id": 123}] if use_crosswalk else [])

    checked = datetime.now(timezone.utc)
    source = {"full_name": "Test Player", "espn_id": 123, "position": "WR", "team": "BUF", "injury_status": "Sus"}
    if use_crosswalk:
        source.pop("espn_id")
    monkeypatch.setattr(projections, "fetch_cached", lambda url, ttl: ({"a": source} if "/players/" in url else [], checked))
    database = MagicMock()
    database.scalars.side_effect = [[], MagicMock(all=lambda: []), [SimpleNamespace(gsis_id="local-id", espn_id="123", headshot=None)]]
    result = projections.get_weekly_projections(database, 2026, 1, "ppr")["players"][0]
    assert result["player_id"] == "local-id"
    assert result["availability"] == "not_playing"


def test_crosswalk_matches_exact_sleeper_id_without_changing_source():
    raw = {"8134": {"full_name": "Khalil Shakir", "injury_body_part": "Ankle"}}
    rows = [{"sleeper_id": 8134, "gsis_id": "00-0037261", "espn_id": 4373678}]
    enriched = enrich_player_ids(raw, rows)
    assert "gsis_id" not in raw["8134"]
    assert match_player_record(build_player_index(enriched), "00-0037261")["injury_body_part"] == "Ankle"


def test_crosswalk_conflicts_do_not_assign_a_players_injury():
    raw = {"1": {"injury_status": "Out"}}
    rows = [{"sleeper_id": 1, "gsis_id": "a"}, {"sleeper_id": 1, "gsis_id": "b"}]
    assert enrich_player_ids(raw, rows) == raw


def test_crosswalk_failure_is_optional_and_backs_off(monkeypatch):
    from services import player_availability as service
    monkeypatch.setattr(service, "_crosswalk", [])
    monkeypatch.setattr(service, "_refresh_at", 0)
    monkeypatch.setattr(service, "configure_requests_ca_bundle", lambda: None)
    loader = MagicMock(side_effect=RuntimeError("Upstream unavailable"))
    monkeypatch.setattr(service.nfl, "load_ff_playerids", loader)
    assert service.load_player_id_crosswalk() == []
    assert service.load_player_id_crosswalk() == []
    loader.assert_called_once()
