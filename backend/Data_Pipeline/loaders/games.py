"""Import NFL schedule and game data from NFLverse into PostgreSQL."""

from datetime import date, datetime, time
from typing import Any

import nflreadpy as nfl

from data_pipeline.utils import bulk_upsert, clean_value
from models.game import Game


GAME_COLUMNS = [
    "game_id",
    "season",
    "game_type",
    "week",
    "gameday",
    "weekday",
    "gametime",
    "away_team",
    "away_score",
    "home_team",
    "home_score",
    "location",
    "result",
    "total",
    "overtime",
    "away_rest",
    "home_rest",
    "away_moneyline",
    "home_moneyline",
    "spread_line",
    "away_spread_odds",
    "home_spread_odds",
    "total_line",
    "under_odds",
    "over_odds",
    "div_game",
    "roof",
    "surface",
    "temp",
    "wind",
    "away_qb_id",
    "home_qb_id",
    "away_qb_name",
    "home_qb_name",
    "away_coach",
    "home_coach",
    "referee",
    "stadium_id",
    "stadium",
]


def parse_date(value: Any) -> date | None:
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


def parse_time(value: Any) -> time | None:
    if value is None:
        return None

    if isinstance(value, time):
        return value

    if isinstance(value, datetime):
        return value.time()

    if isinstance(value, str):
        for pattern in ("%H:%M", "%H:%M:%S"):
            try:
                return datetime.strptime(value, pattern).time()
            except ValueError:
                continue

    return None


def clean_integer(value: Any) -> int | None:
    if value is None:
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clean_float(value: Any) -> float | None:
    if value is None:
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clean_boolean(value: Any) -> bool | None:
    if value is None:
        return None

    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)):
        return bool(value)

    if isinstance(value, str):
        normalized = value.strip().lower()

        if normalized in {"true", "t", "1", "yes"}:
            return True

        if normalized in {"false", "f", "0", "no"}:
            return False

    return None


def load_game_records() -> list[dict]:
    dataframe = nfl.load_schedules()

    missing_columns = [
        column for column in GAME_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"NFLverse schedule data is missing columns: {missing_columns}"
        )

    records: list[dict] = []

    for row in dataframe.select(GAME_COLUMNS).iter_rows(named=True):
        if not row["game_id"]:
            continue

        records.append(
            {
                "game_id": clean_value(row["game_id"]),
                "season": clean_integer(row["season"]),
                "game_type": clean_value(row["game_type"]),
                "week": clean_integer(row["week"]),
                "gameday": parse_date(row["gameday"]),
                "weekday": clean_value(row["weekday"]),
                "gametime": parse_time(row["gametime"]),
                "away_team": clean_value(row["away_team"]),
                "away_score": clean_integer(row["away_score"]),
                "home_team": clean_value(row["home_team"]),
                "home_score": clean_integer(row["home_score"]),
                "location": clean_value(row["location"]),
                "result": clean_integer(row["result"]),
                "total": clean_integer(row["total"]),
                "overtime": clean_boolean(row["overtime"]),
                "away_rest": clean_integer(row["away_rest"]),
                "home_rest": clean_integer(row["home_rest"]),
                "away_moneyline": clean_float(row["away_moneyline"]),
                "home_moneyline": clean_float(row["home_moneyline"]),
                "spread_line": clean_float(row["spread_line"]),
                "away_spread_odds": clean_float(row["away_spread_odds"]),
                "home_spread_odds": clean_float(row["home_spread_odds"]),
                "total_line": clean_float(row["total_line"]),
                "under_odds": clean_float(row["under_odds"]),
                "over_odds": clean_float(row["over_odds"]),
                "div_game": clean_boolean(row["div_game"]),
                "roof": clean_value(row["roof"]),
                "surface": clean_value(row["surface"]),
                "temp": clean_float(row["temp"]),
                "wind": clean_float(row["wind"]),
                "away_qb_id": clean_value(row["away_qb_id"]),
                "home_qb_id": clean_value(row["home_qb_id"]),
                "away_qb_name": clean_value(row["away_qb_name"]),
                "home_qb_name": clean_value(row["home_qb_name"]),
                "away_coach": clean_value(row["away_coach"]),
                "home_coach": clean_value(row["home_coach"]),
                "referee": clean_value(row["referee"]),
                "stadium_id": clean_value(row["stadium_id"]),
                "stadium": clean_value(row["stadium"]),
            }
        )

    return records


def import_games() -> None:
    print("Downloading and cleaning NFL schedule data...")

    records = load_game_records()

    imported_count = bulk_upsert(
        model=Game,
        records=records,
        conflict_columns=[Game.game_id],
        update_column_names=[
            column for column in GAME_COLUMNS
            if column != "game_id"
        ],
        chunk_size=500,
    )

    print(f"Successfully imported {imported_count} NFL games.")


if __name__ == "__main__":
    import_games()