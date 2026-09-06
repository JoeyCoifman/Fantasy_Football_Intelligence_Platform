"""Import weekly fantasy-relevant player statistics from NFLverse."""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from datetime import date
from typing import Any

import nflreadpy as nfl
import requests

from data_pipeline.certificates import configure_requests_ca_bundle
from app.database import SessionLocal
from data_pipeline.exceptions import DatasetNotAvailableYetError
from data_pipeline.utils import bulk_upsert, chunk_records
from models.game import Game
from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat


DEFAULT_SEASON = 2025
DEFAULT_BATCH_SIZE = 500
DOWNLOAD_TIMEOUT_SECONDS = 20
WEEKLY_STATS_URL_TEMPLATE = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "stats_player/stats_player_week_{season}.parquet"
)

configure_requests_ca_bundle()

SOURCE_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "player_id": ("player_id",),
    "season": ("season",),
    "week": ("week",),
    "season_type": ("season_type",),
    "team": ("team",),
    "opponent_team": ("opponent_team",),
    "position": ("position",),
    "attempts": ("attempts",),
    "completions": ("completions",),
    "passing_yards": ("passing_yards",),
    "passing_tds": ("passing_tds",),
    "passing_interceptions": ("passing_interceptions", "interceptions"),
    "passing_air_yards": ("passing_air_yards",),
    "passing_first_downs": ("passing_first_downs",),
    "passing_epa": ("passing_epa",),
    "passing_cpoe": ("passing_cpoe",),
    "carries": ("carries",),
    "rushing_yards": ("rushing_yards",),
    "rushing_tds": ("rushing_tds",),
    "rushing_first_downs": ("rushing_first_downs",),
    "rushing_epa": ("rushing_epa",),
    "targets": ("targets",),
    "receptions": ("receptions",),
    "receiving_yards": ("receiving_yards",),
    "receiving_tds": ("receiving_tds",),
    "receiving_air_yards": ("receiving_air_yards",),
    "receiving_yards_after_catch": ("receiving_yards_after_catch",),
    "receiving_first_downs": ("receiving_first_downs",),
    "receiving_epa": ("receiving_epa",),
    "target_share": ("target_share",),
    "air_yards_share": ("air_yards_share",),
    "wopr": ("wopr",),
    "fantasy_points": ("fantasy_points",),
    "fantasy_points_ppr": ("fantasy_points_ppr",),
}

OPTIONAL_SOURCE_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "kicking_fg_made": (
        "kicking_fg_made",
        "field_goals_made",
        "fg_made",
        "fgm",
    ),
    "kicking_fg_attempts": (
        "kicking_fg_attempts",
        "field_goals_attempted",
        "field_goal_attempts",
        "fg_attempts",
        "fg_att",
        "fga",
    ),
    "kicking_fg_missed": (
        "kicking_fg_missed",
        "field_goals_missed",
        "fg_missed",
        "fg_miss",
        "fgmiss",
    ),
    "kicking_fg_made_0_19": (
        "kicking_fg_made_0_19",
        "fg_made_0_19",
        "fgm_0_19",
    ),
    "kicking_fg_made_20_29": (
        "kicking_fg_made_20_29",
        "fg_made_20_29",
        "fgm_20_29",
    ),
    "kicking_fg_made_30_39": (
        "kicking_fg_made_30_39",
        "fg_made_30_39",
        "fgm_30_39",
    ),
    "kicking_fg_made_40_49": (
        "kicking_fg_made_40_49",
        "fg_made_40_49",
        "fgm_40_49",
    ),
    "kicking_fg_made_50_59": (
        "kicking_fg_made_50_59",
        "fg_made_50_59",
        "fgm_50_59",
    ),
    "kicking_fg_made_60_plus": (
        "kicking_fg_made_60_plus",
        "fg_made_60_plus",
        "fg_made_60_",
        "fgm_60_plus",
        "fgm_60_",
    ),
    "kicking_xp_made": (
        "kicking_xp_made",
        "extra_points_made",
        "xp_made",
        "xpm",
    ),
    "kicking_xp_attempts": (
        "kicking_xp_attempts",
        "extra_points_attempted",
        "extra_point_attempts",
        "xp_attempts",
        "xpa",
    ),
    "kicking_xp_missed": (
        "kicking_xp_missed",
        "extra_points_missed",
        "xp_missed",
        "xpmiss",
    ),
}

INTEGER_FIELDS = {
    "season",
    "week",
    "attempts",
    "completions",
    "passing_tds",
    "passing_interceptions",
    "passing_first_downs",
    "carries",
    "rushing_tds",
    "rushing_first_downs",
    "targets",
    "receptions",
    "receiving_tds",
    "receiving_first_downs",
    "kicking_fg_made",
    "kicking_fg_attempts",
    "kicking_fg_missed",
    "kicking_fg_made_0_19",
    "kicking_fg_made_20_29",
    "kicking_fg_made_30_39",
    "kicking_fg_made_40_49",
    "kicking_fg_made_50_59",
    "kicking_fg_made_60_plus",
    "kicking_xp_made",
    "kicking_xp_attempts",
    "kicking_xp_missed",
}

FLOAT_FIELDS = {
    "passing_yards",
    "passing_air_yards",
    "passing_epa",
    "passing_cpoe",
    "rushing_yards",
    "rushing_epa",
    "receiving_yards",
    "receiving_air_yards",
    "receiving_yards_after_catch",
    "receiving_epa",
    "target_share",
    "air_yards_share",
    "wopr",
    "fantasy_points",
    "fantasy_points_ppr",
}

STRING_FIELDS = {
    "player_id",
    "game_id",
    "season_type",
    "team",
    "opponent_team",
    "position",
}

UPSERT_COLUMNS = [
    column.name
    for column in WeeklyFantasyStat.__table__.columns
    if column.name != "weekly_stat_id"
]

UPDATE_COLUMNS = [
    column
    for column in UPSERT_COLUMNS
    if column not in {"player_id", "game_id"}
]


@dataclass(frozen=True)
class ReferenceData:
    """Existing database keys required to satisfy foreign keys."""

    player_ids: set[str]
    team_abbreviations: set[str]
    game_ids_by_matchup: dict[tuple[int, int, str, str], str]


@dataclass
class TransformSummary:
    """Counts collected while validating weekly stat rows."""

    source_rows: int = 0
    valid_records: int = 0
    skipped_missing_player_id: int = 0
    skipped_unknown_player_id: int = 0
    skipped_invalid_team: int = 0
    skipped_invalid_opponent_team: int = 0
    skipped_missing_game_id: int = 0

    @property
    def skipped_rows(self) -> int:
        return (
            self.skipped_missing_player_id
            + self.skipped_unknown_player_id
            + self.skipped_invalid_team
            + self.skipped_invalid_opponent_team
            + self.skipped_missing_game_id
        )


def is_null_like(value: Any) -> bool:
    """Return True for None and NaN-like scalar values."""
    if value is None:
        return True

    if isinstance(value, float) and math.isnan(value):
        return True

    return False


def clean_string(value: Any) -> str | None:
    """Convert source values into stripped strings or None."""
    if is_null_like(value):
        return None

    cleaned = str(value).strip()
    return cleaned or None


def clean_integer(value: Any) -> int | None:
    """Convert source values into integers where possible."""
    if is_null_like(value):
        return None

    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clean_float(value: Any) -> float | None:
    """Convert source values into finite floats where possible."""
    if is_null_like(value):
        return None

    try:
        cleaned = float(value)
    except (TypeError, ValueError):
        return None

    if math.isnan(cleaned) or math.isinf(cleaned):
        return None

    return cleaned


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


def ensure_weekly_stats_dataset_available(season: int) -> None:
    """Fail fast when the current-season weekly stats file is unpublished."""
    url = WEEKLY_STATS_URL_TEMPLATE.format(season=season)

    response = requests.head(
        url,
        allow_redirects=True,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
    )

    if response.status_code != 404:
        return

    if season == determine_current_nfl_season():
        raise DatasetNotAvailableYetError(
            "Weekly player statistics for the current NFL season "
            f"({season}) have not been published by nflverse yet: {url}"
        )

    raise ConnectionError(
        "Historical weekly player statistics dataset was not found: "
        f"{url}"
    )


def is_current_season_weekly_stats_404(
    error: Exception,
    seasons: list[int],
) -> bool:
    """Return True for nflreadpy-wrapped current-season weekly stats 404s."""
    message = str(error)

    if "404" not in message:
        return False

    current_season = determine_current_nfl_season()

    return any(
        season == current_season
        and WEEKLY_STATS_URL_TEMPLATE.format(season=season) in message
        for season in seasons
    )


def validate_source_columns(columns: list[str]) -> dict[str, str]:
    """Resolve model fields to NFLverse source columns."""
    available_columns = set(columns)
    resolved_columns: dict[str, str] = {}
    missing_columns: dict[str, tuple[str, ...]] = {}

    for model_field, aliases in SOURCE_COLUMN_ALIASES.items():
        source_column = next(
            (alias for alias in aliases if alias in available_columns),
            None,
        )

        if source_column is None:
            missing_columns[model_field] = aliases
        else:
            resolved_columns[model_field] = source_column

    for model_field, aliases in OPTIONAL_SOURCE_COLUMN_ALIASES.items():
        source_column = next(
            (alias for alias in aliases if alias in available_columns),
            None,
        )

        if source_column is not None:
            resolved_columns[model_field] = source_column

    if missing_columns:
        formatted = {
            field: list(aliases)
            for field, aliases in missing_columns.items()
        }
        raise ValueError(
            "NFLverse weekly player stats data is missing required "
            f"columns: {formatted}"
        )

    return resolved_columns


def clean_field(field_name: str, value: Any) -> int | float | str | None:
    """Clean one value according to the WeeklyFantasyStat model field."""
    if field_name in INTEGER_FIELDS:
        return clean_integer(value)

    if field_name in FLOAT_FIELDS:
        return clean_float(value)

    if field_name in STRING_FIELDS:
        return clean_string(value)

    return None


def int_or_zero(value: Any) -> int:
    """Return a safe integer for optional stat calculations."""
    return int(value or 0)


def calculate_kicker_fantasy_points(
    record: dict[str, Any],
) -> float:
    """
    Calculate fantasy points for kickers from kicking categories.

    Kicker scoring is not PPR-sensitive. The platform uses common fantasy
    scoring: 3 points for field goals under 40 yards, 4 for 40-49, 5 for
    50-59, 6 for 60+, 1 for made extra points, and -1 for missed kicks.
    """
    made_0_19 = int_or_zero(
        record.get("kicking_fg_made_0_19")
    )
    made_20_29 = int_or_zero(
        record.get("kicking_fg_made_20_29")
    )
    made_30_39 = int_or_zero(
        record.get("kicking_fg_made_30_39")
    )
    made_40_49 = int_or_zero(
        record.get("kicking_fg_made_40_49")
    )
    made_50_59 = int_or_zero(
        record.get("kicking_fg_made_50_59")
    )
    made_60_plus = int_or_zero(
        record.get("kicking_fg_made_60_plus")
    )
    total_field_goals_made = int_or_zero(
        record.get("kicking_fg_made")
    )
    known_bucket_makes = (
        made_0_19
        + made_20_29
        + made_30_39
        + made_40_49
        + made_50_59
        + made_60_plus
    )
    unbucketed_under_40_makes = max(
        total_field_goals_made
        - known_bucket_makes,
        0,
    )
    missed_field_goals = int_or_zero(
        record.get("kicking_fg_missed")
    )
    made_extra_points = int_or_zero(
        record.get("kicking_xp_made")
    )
    missed_extra_points = int_or_zero(
        record.get("kicking_xp_missed")
    )

    if (
        made_0_19
        + made_20_29
        + made_30_39
        + made_40_49
        + made_50_59
        + made_60_plus
        + unbucketed_under_40_makes
        + missed_field_goals
        + made_extra_points
        + missed_extra_points
        == 0
    ):
        return 0.0

    points = (
        (
            made_0_19
            + made_20_29
            + made_30_39
            + unbucketed_under_40_makes
        )
        * 3
        + made_40_49
        * 4
        + made_50_59
        * 5
        + made_60_plus
        * 6
        + made_extra_points
        - missed_field_goals
        - missed_extra_points
    )

    return round(
        float(points),
        2,
    )


def apply_kicker_fantasy_points(
    record: dict[str, Any],
) -> None:
    """Fill missing kicker fantasy points from field-goal data."""
    if str(record.get("position") or "").upper() != "K":
        return

    kicker_points = calculate_kicker_fantasy_points(
        record,
    )

    if kicker_points <= 0:
        return

    if not record.get("fantasy_points"):
        record["fantasy_points"] = kicker_points

    if not record.get("fantasy_points_ppr"):
        record["fantasy_points_ppr"] = kicker_points


def load_reference_data(seasons: list[int]) -> ReferenceData:
    """Read existing foreign-key targets from the database."""
    database = SessionLocal()

    try:
        player_ids = {
            player_id
            for (player_id,) in database.query(Player.gsis_id).all()
            if player_id
        }
        team_abbreviations = {
            team_abbr
            for (team_abbr,) in database.query(Team.team_abbr).all()
            if team_abbr
        }
        game_rows = (
            database.query(
                Game.game_id,
                Game.season,
                Game.week,
                Game.away_team,
                Game.home_team,
            )
            .filter(Game.season.in_(seasons))
            .all()
        )
    finally:
        database.close()

    game_ids_by_matchup: dict[tuple[int, int, str, str], str] = {}

    for game_id, season, week, away_team, home_team in game_rows:
        if not all((game_id, season, week, away_team, home_team)):
            continue

        game_ids_by_matchup[
            (int(season), int(week), away_team, home_team)
        ] = game_id
        game_ids_by_matchup[
            (int(season), int(week), home_team, away_team)
        ] = game_id

    return ReferenceData(
        player_ids=player_ids,
        team_abbreviations=team_abbreviations,
        game_ids_by_matchup=game_ids_by_matchup,
    )


def build_record(
    *,
    row: dict[str, Any],
    resolved_columns: dict[str, str],
    reference_data: ReferenceData,
    summary: TransformSummary,
) -> dict[str, Any] | None:
    """Transform and validate one NFLverse weekly stat row."""
    cleaned = {
        field: clean_field(field, row[resolved_columns[field]])
        for field in SOURCE_COLUMN_ALIASES
    }
    cleaned.update(
        {
            field: clean_field(field, row[source_column])
            for field, source_column in resolved_columns.items()
            if field in OPTIONAL_SOURCE_COLUMN_ALIASES
        }
    )
    apply_kicker_fantasy_points(cleaned)

    player_id = cleaned["player_id"]
    if not player_id:
        summary.skipped_missing_player_id += 1
        return None

    if player_id not in reference_data.player_ids:
        summary.skipped_unknown_player_id += 1
        return None

    team = cleaned["team"]
    if team not in reference_data.team_abbreviations:
        summary.skipped_invalid_team += 1
        return None

    opponent_team = cleaned["opponent_team"]
    if opponent_team not in reference_data.team_abbreviations:
        summary.skipped_invalid_opponent_team += 1
        return None

    season = cleaned["season"]
    week = cleaned["week"]
    if season is None or week is None:
        summary.skipped_missing_game_id += 1
        return None

    game_id = reference_data.game_ids_by_matchup.get(
        (season, week, team, opponent_team)
    )
    if not game_id:
        summary.skipped_missing_game_id += 1
        return None

    cleaned["game_id"] = game_id
    summary.valid_records += 1
    return cleaned


def load_weekly_stat_records(
    *,
    seasons: list[int] | None = None,
    reference_data: ReferenceData | None = None,
) -> tuple[list[dict[str, Any]], TransformSummary]:
    """Download, clean, and validate weekly fantasy stat records."""
    seasons = seasons or [DEFAULT_SEASON]
    print(f"Downloading NFLverse weekly player stats for seasons: {seasons}")

    for season in seasons:
        ensure_weekly_stats_dataset_available(season)

    try:
        dataframe = nfl.load_player_stats(
            seasons=seasons,
            summary_level="week",
        )
    except ConnectionError as error:
        if is_current_season_weekly_stats_404(error, seasons):
            raise DatasetNotAvailableYetError(
                "Weekly player statistics for the current NFL season "
                "have not been published by nflverse yet."
            ) from error

        raise

    resolved_columns = validate_source_columns(dataframe.columns)
    reference_data = reference_data or load_reference_data(seasons)
    summary = TransformSummary(source_rows=dataframe.height)

    print(
        "Loaded reference data: "
        f"{len(reference_data.player_ids)} players, "
        f"{len(reference_data.team_abbreviations)} teams, "
        f"{len(reference_data.game_ids_by_matchup)} game matchups."
    )

    records: list[dict[str, Any]] = []

    for row in dataframe.iter_rows(named=True):
        record = build_record(
            row=row,
            resolved_columns=resolved_columns,
            reference_data=reference_data,
            summary=summary,
        )

        if record is not None:
            records.append(record)

    return records, summary


def print_summary(summary: TransformSummary, imported_count: int = 0) -> None:
    """Print import progress and row-level validation results."""
    print("Weekly fantasy stats import summary:")
    print(f"- Source rows: {summary.source_rows}")
    print(f"- Valid records: {summary.valid_records}")
    print(f"- Skipped rows: {summary.skipped_rows}")
    print(f"  - Missing player_id: {summary.skipped_missing_player_id}")
    print(f"  - Unknown player_id: {summary.skipped_unknown_player_id}")
    print(f"  - Invalid team: {summary.skipped_invalid_team}")
    print(
        f"  - Invalid opponent_team: "
        f"{summary.skipped_invalid_opponent_team}"
    )
    print(f"  - Missing game_id: {summary.skipped_missing_game_id}")
    print(f"- Upserted records: {imported_count}")


def import_weekly_stats(
    *,
    seasons: list[int] | None = None,
    dry_run: bool = False,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> int:
    """Insert or update weekly fantasy stats."""
    seasons = seasons or [DEFAULT_SEASON]
    records, summary = load_weekly_stat_records(seasons=seasons)

    if dry_run:
        print("Dry run enabled; no records will be inserted.")
        print_summary(summary)
        return 0

    imported_count = 0

    for batch_number, batch in enumerate(
        chunk_records(records, batch_size),
        start=1,
    ):
        print(
            f"Upserting batch {batch_number} "
            f"({len(batch)} records)..."
        )
        imported_count += bulk_upsert(
            model=WeeklyFantasyStat,
            records=batch,
            conflict_columns=[
                WeeklyFantasyStat.player_id,
                WeeklyFantasyStat.game_id,
            ],
            update_column_names=UPDATE_COLUMNS,
            chunk_size=batch_size,
        )

    print_summary(summary, imported_count)
    return imported_count


def parse_args() -> argparse.Namespace:
    """Parse command-line options for the weekly stats loader."""
    parser = argparse.ArgumentParser(
        description="Import NFLverse weekly fantasy player statistics.",
    )
    parser.add_argument(
        "--season",
        type=int,
        action="append",
        dest="seasons",
        help=(
            "NFL season to import. Can be passed multiple times. "
            f"Defaults to {DEFAULT_SEASON}."
        ),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Database upsert batch size. Defaults to {DEFAULT_BATCH_SIZE}.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Download and validate records without inserting them.",
    )
    return parser.parse_args()


def main() -> None:
    """Run the weekly fantasy stats import from the command line."""
    args = parse_args()
    import_weekly_stats(
        seasons=args.seasons or [DEFAULT_SEASON],
        dry_run=args.dry_run,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
