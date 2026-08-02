"""Load NFL play-by-play data into the plays table."""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from datetime import date
from math import isnan
from typing import Any

import nflreadpy as nfl
import requests
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import SessionLocal
from data_pipeline.certificates import configure_requests_ca_bundle
from data_pipeline.exceptions import DatasetNotAvailableYetError
from models.game import Game
from models.play import Play


DEFAULT_BATCH_SIZE = 1000
DOWNLOAD_TIMEOUT_SECONDS = 20
PLAY_BY_PLAY_URL_TEMPLATE = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "pbp/play_by_play_{season}.parquet"
)

configure_requests_ca_bundle()


def clean_value(value: Any) -> Any:
    """Convert dataframe null-like values into Python None."""
    if value is None:
        return None

    try:
        if isinstance(value, float) and isnan(value):
            return None
    except TypeError:
        pass

    return value


def clean_string(value: Any) -> str | None:
    """Return a cleaned string or None."""
    cleaned_value = clean_value(value)

    if cleaned_value is None:
        return None

    text = str(cleaned_value).strip()

    if not text or text.lower() in {"nan", "none", "null"}:
        return None

    return text


def clean_integer(value: Any) -> int | None:
    """Return an integer or None."""
    cleaned_value = clean_value(value)

    if cleaned_value is None:
        return None

    try:
        return int(float(cleaned_value))
    except (TypeError, ValueError):
        return None


def clean_float(value: Any) -> float | None:
    """Return a float or None."""
    cleaned_value = clean_value(value)

    if cleaned_value is None:
        return None

    try:
        return float(cleaned_value)
    except (TypeError, ValueError):
        return None


def clean_boolean(value: Any) -> bool:
    """Convert NFLverse indicator values into booleans."""
    cleaned_value = clean_value(value)

    if cleaned_value is None:
        return False

    if isinstance(cleaned_value, bool):
        return cleaned_value

    if isinstance(cleaned_value, (int, float)):
        return cleaned_value == 1

    return str(cleaned_value).strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }


def determine_current_nfl_season(today: date | None = None) -> int:
    """
    Determine the NFL season using the updater's date rules.

    January and February belong to the season that began during the
    previous calendar year. March through December use the current year.
    """
    current_date = today or date.today()

    if current_date.month <= 2:
        return current_date.year - 1

    return current_date.year


def ensure_play_by_play_dataset_available(season: int) -> None:
    """Fail fast when the current-season play-by-play file is unpublished."""
    url = PLAY_BY_PLAY_URL_TEMPLATE.format(season=season)

    response = requests.head(
        url,
        allow_redirects=True,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
    )

    if response.status_code != 404:
        return

    if season == determine_current_nfl_season():
        raise DatasetNotAvailableYetError(
            "Play-by-play data for the current NFL season "
            f"({season}) have not been published by nflverse yet: {url}"
        )

    raise ConnectionError(
        "Historical play-by-play dataset was not found: "
        f"{url}"
    )


def is_current_season_play_by_play_404(
    error: Exception,
    seasons: list[int],
) -> bool:
    """Return True for nflreadpy-wrapped current-season PBP 404s."""
    message = str(error)

    if "404" not in message:
        return False

    current_season = determine_current_nfl_season()

    return any(
        season == current_season
        and PLAY_BY_PLAY_URL_TEMPLATE.format(season=season) in message
        for season in seasons
    )


def first_non_empty(*values: Any) -> str | None:
    """Return the first usable string from a list of candidate values."""
    for value in values:
        cleaned = clean_string(value)

        if cleaned is not None:
            return cleaned

    return None


def dataframe_rows(dataframe: Any) -> Iterable[dict[str, Any]]:
    """
    Convert a Polars or pandas-style dataframe into row dictionaries.

    nflreadpy currently returns a Polars DataFrame, but this keeps the loader
    flexible if that changes later.
    """
    if hasattr(dataframe, "iter_rows"):
        yield from dataframe.iter_rows(named=True)
        return

    if hasattr(dataframe, "to_dict"):
        records = dataframe.to_dict(orient="records")
        yield from records
        return

    raise TypeError(
        f"Unsupported dataframe type: {type(dataframe).__name__}"
    )


def build_play_record(row: dict[str, Any]) -> dict[str, Any] | None:
    """Map one NFLverse play row into the compact plays-table structure."""
    game_id = clean_string(row.get("game_id"))
    play_id = clean_integer(row.get("play_id"))
    season = clean_integer(row.get("season"))

    if game_id is None or play_id is None or season is None:
        return None

    touchdown_player_name = first_non_empty(
        row.get("td_player_name"),
        row.get("fantasy_player_name")
        if clean_boolean(row.get("touchdown"))
        else None,
        row.get("receiver_player_name")
        if clean_boolean(row.get("receiving_td"))
        else None,
        row.get("rusher_player_name")
        if clean_boolean(row.get("rushing_td"))
        else None,
        row.get("interception_player_name")
        if clean_boolean(row.get("return_touchdown"))
        else None,
    )

    return {
        "game_id": game_id,
        "play_id": play_id,
        "season": season,
        "week": clean_integer(row.get("week")),
        "quarter": clean_integer(row.get("qtr")),
        "game_clock": clean_string(row.get("time")),
        "description": clean_string(row.get("desc")),
        "play_type": clean_string(row.get("play_type")),
        "possession_team": clean_string(row.get("posteam")),
        "defensive_team": clean_string(row.get("defteam")),
        "down": clean_integer(row.get("down")),
        "yards_to_go": clean_integer(row.get("ydstogo")),
        "yardline_100": clean_float(row.get("yardline_100")),
        "yards_gained": clean_float(row.get("yards_gained")),
        "first_down": clean_boolean(row.get("first_down")),
        "touchdown": clean_boolean(row.get("touchdown")),
        "passer_player_id": clean_string(
            row.get("passer_player_id")
            or row.get("passer_id")
        ),
        "passer_player_name": first_non_empty(
            row.get("passer_player_name"),
            row.get("passer"),
        ),
        "receiver_player_id": clean_string(
            row.get("receiver_player_id")
            or row.get("receiver_id")
        ),
        "receiver_player_name": first_non_empty(
            row.get("receiver_player_name"),
            row.get("receiver"),
        ),
        "rusher_player_id": clean_string(
            row.get("rusher_player_id")
            or row.get("rusher_id")
        ),
        "rusher_player_name": first_non_empty(
            row.get("rusher_player_name"),
            row.get("rusher"),
        ),
        "touchdown_player_name": touchdown_player_name,
        "field_goal_result": clean_string(
            row.get("field_goal_result")
        ),
        "extra_point_result": clean_string(
            row.get("extra_point_result")
        ),
        "two_point_conversion_result": clean_string(
            row.get("two_point_conv_result")
        ),
        "interception": clean_boolean(row.get("interception")),
        "interception_player_name": clean_string(
            row.get("interception_player_name")
        ),
        "fumble_lost": clean_boolean(row.get("fumble_lost")),
        "sack": clean_boolean(row.get("sack")),
        "sack_player_name": clean_string(
            row.get("sack_player_name")
        ),
        "penalty": clean_boolean(row.get("penalty")),
        "penalty_team": clean_string(row.get("penalty_team")),
        "penalty_player_name": clean_string(
            row.get("penalty_player_name")
        ),
        "penalty_yards": clean_float(row.get("penalty_yards")),
        "home_score": clean_integer(
            row.get("total_home_score")
        ),
        "away_score": clean_integer(
            row.get("total_away_score")
        ),
        "epa": clean_float(row.get("epa")),
        "wpa": clean_float(row.get("wpa")),
        "drive_number": clean_integer(
            row.get("drive") or row.get("fixed_drive")
        ),
        "drive_result": first_non_empty(
            row.get("drive_result"),
            row.get("fixed_drive_result"),
        ),
        "drive_ended_with_score": clean_boolean(
            row.get("drive_ended_with_score")
        ),
    }


def chunk_records(
    records: list[dict[str, Any]],
    batch_size: int,
) -> Iterable[list[dict[str, Any]]]:
    """Yield fixed-size batches."""
    for start_index in range(0, len(records), batch_size):
        yield records[start_index : start_index + batch_size]


def load_plays(
    seasons: list[int],
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
) -> None:
    """Load play-by-play rows for one or more seasons."""
    print(f"Loading play-by-play for seasons: {seasons}")

    for season in seasons:
        ensure_play_by_play_dataset_available(season)

    try:
        dataframe = nfl.load_pbp(seasons)
    except ConnectionError as error:
        if is_current_season_play_by_play_404(error, seasons):
            raise DatasetNotAvailableYetError(
                "Play-by-play data for the current NFL season have "
                "not been published by nflverse yet."
            ) from error

        raise

    print(f"Source shape: {dataframe.shape}")

    database: Session = SessionLocal()

    try:
        known_game_ids = set(
            database.scalars(select(Game.game_id)).all()
        )

        records: list[dict[str, Any]] = []

        skipped_missing_identity = 0
        skipped_unknown_game = 0

        for row in dataframe_rows(dataframe):
            record = build_play_record(row)

            if record is None:
                skipped_missing_identity += 1
                continue

            if record["game_id"] not in known_game_ids:
                skipped_unknown_game += 1
                continue

            records.append(record)

        print(f"Prepared records: {len(records)}")
        print(
            f"Skipped missing game/play/season: "
            f"{skipped_missing_identity}"
        )
        print(f"Skipped unknown game IDs: {skipped_unknown_game}")

        if dry_run:
            print("Dry run complete. No database changes were made.")
            return

        total_upserted = 0

        for batch_number, batch in enumerate(
            chunk_records(records, batch_size),
            start=1,
        ):
            statement = insert(Play).values(batch)

            update_columns = {
                column.name: getattr(statement.excluded, column.name)
                for column in Play.__table__.columns
                if column.name not in {
                    "play_record_id",
                    "game_id",
                    "play_id",
                }
            }

            statement = statement.on_conflict_do_update(
                index_elements=["game_id", "play_id"],
                set_=update_columns,
            )

            database.execute(statement)
            database.commit()

            total_upserted += len(batch)

            print(
                f"Batch {batch_number}: "
                f"upserted {len(batch)} records"
            )

        print(f"Finished. Upserted records: {total_upserted}")

    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Load NFL play-by-play records.",
    )

    parser.add_argument(
        "--season",
        dest="seasons",
        type=int,
        action="append",
        required=True,
        help=(
            "Season to load. Repeat the flag to load multiple seasons, "
            "for example: --season 2024 --season 2025"
        ),
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_arguments()

    load_plays(
        seasons=arguments.seasons,
        batch_size=arguments.batch_size,
        dry_run=arguments.dry_run,
    )
