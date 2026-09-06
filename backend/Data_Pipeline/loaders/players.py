"""Import NFL player data from NFLverse into PostgreSQL."""

from datetime import date, datetime
from typing import Any

import nflreadpy as nfl

from Data_Pipeline.utils import bulk_upsert, clean_value
from models.player import Player


PLAYER_COLUMNS = [
    "gsis_id",
    "display_name",
    "common_first_name",
    "first_name",
    "last_name",
    "short_name",
    "football_name",
    "suffix",
    "esb_id",
    "nfl_id",
    "pfr_id",
    "pff_id",
    "espn_id",
    "birth_date",
    "position_group",
    "position",
    "height",
    "weight",
    "headshot",
    "college_name",
    "college_conference",
    "jersey_number",
    "rookie_season",
    "last_season",
    "latest_team",
    "status",
    "years_of_experience",
    "draft_year",
    "draft_round",
    "draft_pick",
    "draft_team",
]


def parse_date(value: Any) -> date | None:
    """Convert an NFLverse date value into a Python date."""
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None

    return None


def clean_integer(value: Any) -> int | None:
    """Convert numeric values into integers where possible."""
    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def valid_team_abbreviations() -> set[str]:
    """Return every team abbreviation available from NFLverse."""
    teams = nfl.load_teams()
    return set(teams.get_column("team_abbr").drop_nulls().to_list())


def load_player_records() -> list[dict]:
    """Download and transform NFLverse player records."""
    dataframe = nfl.load_players()

    missing_columns = [
        column for column in PLAYER_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"NFLverse player data is missing columns: {missing_columns}"
        )

    valid_teams = valid_team_abbreviations()
    records: list[dict] = []

    for row in dataframe.select(PLAYER_COLUMNS).iter_rows(named=True):
        gsis_id = clean_value(row["gsis_id"])
        display_name = clean_value(row["display_name"])

        # The database requires both fields.
        if not gsis_id or not display_name:
            continue

        latest_team = clean_value(row["latest_team"])
        draft_team = clean_value(row["draft_team"])

        # Avoid foreign-key failures for invalid, unknown, or missing teams.
        if latest_team not in valid_teams:
            latest_team = None

        if draft_team not in valid_teams:
            draft_team = None

        records.append(
            {
                "gsis_id": gsis_id,
                "display_name": display_name,
                "common_first_name": clean_value(
                    row["common_first_name"]
                ),
                "first_name": clean_value(row["first_name"]),
                "last_name": clean_value(row["last_name"]),
                "short_name": clean_value(row["short_name"]),
                "football_name": clean_value(row["football_name"]),
                "suffix": clean_value(row["suffix"]),
                "esb_id": clean_value(row["esb_id"]),
                "nfl_id": clean_value(row["nfl_id"]),
                "pfr_id": clean_value(row["pfr_id"]),
                "pff_id": clean_value(row["pff_id"]),
                "espn_id": clean_value(row["espn_id"]),
                "birth_date": parse_date(row["birth_date"]),
                "position_group": clean_value(row["position_group"]),
                "position": clean_value(row["position"]),
                "height": clean_value(row["height"]),
                "weight": clean_integer(row["weight"]),
                "headshot": clean_value(row["headshot"]),
                "college_name": clean_value(row["college_name"]),
                "college_conference": clean_value(
                    row["college_conference"]
                ),
                "jersey_number": clean_integer(row["jersey_number"]),
                "rookie_season": clean_integer(row["rookie_season"]),
                "last_season": clean_integer(row["last_season"]),
                "latest_team": latest_team,
                "status": clean_value(row["status"]),
                "years_of_experience": clean_integer(
                    row["years_of_experience"]
                ),
                "draft_year": clean_integer(row["draft_year"]),
                "draft_round": clean_integer(row["draft_round"]),
                "draft_pick": clean_integer(row["draft_pick"]),
                "draft_team": draft_team,
            }
        )

    return records


def import_players() -> None:
    """Insert or update NFL players."""
    print("Downloading and cleaning NFL player data...")

    records = load_player_records()

    imported_count = bulk_upsert(
        model=Player,
        records=records,
        conflict_columns=[Player.gsis_id],
        update_column_names=[
            column for column in PLAYER_COLUMNS
            if column != "gsis_id"
        ],
        chunk_size=500,
    )

    print(f"Successfully imported {imported_count} NFL players.")


if __name__ == "__main__":
    import_players()
