"""Missing estimates and roster status must not imply health or availability."""

import pytest

from services.weekly_projections import availability, numeric, projection_index


@pytest.mark.parametrize("player,expected", [
    ({"status": "Active", "team": "BUF", "injury_status": "Out"}, "not_playing"),
    ({"status": "Injured Reserve", "team": "BUF"}, "not_playing"),
    ({"status": "Active", "team": "BUF", "injury_status": "Questionable"}, "injured"),
    ({"status": "Active", "team": "BUF", "injury_status": "Doubtful"}, "injured"),
    ({"status": "Active", "team": "BUF", "injury_body_part": "Knee"}, "injured"),
    ({"status": "Active", "team": "BUF"}, "no_injury_reported"),
    ({"status": "Active"}, "unknown"),
    ({}, "unknown"),
])
def test_availability(player, expected):
    assert availability(player)[0] == expected


@pytest.mark.parametrize("placeholder", ["NA", "N/A", "none", "null", "unknown", "-"])
def test_placeholder_designation_preserves_reported_injury(placeholder):
    player = {"status": "Active", "team": "GB", "injury_status": placeholder}
    assert availability(player) == ("no_injury_reported", "No injury reported")
    assert availability({**player, "injury_body_part": "Groin"}) == ("injured", "Injury reported")


def test_missing_and_nonfinite_points_are_not_zero():
    for value in [None, float("nan"), float("inf"), True, "missing"]:
        assert numeric(value) is None
    assert numeric(0) == 0


def test_projection_rows_require_matching_game_context_and_real_points():
    base = {"season": "2026", "week": 1, "season_type": "regular", "category": "proj", "company": "rotowire", "player_id": "123", "updated_at": 1}
    valid = {**base, "stats": {"pts_ppr": 0}}
    rows = [valid, {**base, "updated_at": 2, "stats": {"adp_dd_ppr": 999}},
            {**valid, "week": 2}, {**valid, "season": "2025"},
            {**valid, "company": "other"}, {**valid, "category": "stat"}]
    assert projection_index(rows, 2026, 1) == {"123": valid}


def test_newest_projection_wins():
    base = {"season": "2026", "week": 1, "season_type": "regular", "category": "proj", "company": "rotowire", "player_id": "123", "stats": {"pts_ppr": 12}}
    latest = {**base, "updated_at": 20}
    assert projection_index([latest, {**base, "updated_at": 10}], 2026, 1)["123"] == latest
