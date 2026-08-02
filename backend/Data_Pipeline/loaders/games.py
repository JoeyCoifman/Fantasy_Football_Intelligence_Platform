"""Import NFL schedule and game data into PostgreSQL."""

import argparse
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import nflreadpy as nfl
import requests

from data_pipeline.utils import bulk_upsert, clean_value
from models.game import Game


ESPN_SCOREBOARD_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
)
try:
    EASTERN_TIME = ZoneInfo("America/New_York")
except ZoneInfoNotFoundError:
    EASTERN_TIME = timezone(timedelta(hours=-4), name="EDT")
PRESEASON_WEEKS = [1, 2, 3, 4]
ESPN_TEAM_ALIASES = {
    "JAC": "JAX",
    "LAR": "LA",
    "WSH": "WAS",
}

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


def normalize_team_abbr(value: Any) -> str | None:
    abbreviation = clean_value(value)

    if not abbreviation:
        return None

    normalized = str(abbreviation).strip().upper()

    return ESPN_TEAM_ALIASES.get(normalized, normalized)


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


def parse_espn_datetime(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        parsed_datetime = datetime.fromisoformat(
            value.replace("Z", "+00:00"),
        )
    except ValueError:
        return None

    return parsed_datetime.astimezone(EASTERN_TIME)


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


def clean_score(value: Any, completed: bool) -> int | None:
    if not completed:
        return None

    return clean_integer(value)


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


def load_espn_preseason_records(
    seasons: list[int],
    *,
    verify_tls: bool = True,
) -> list[dict]:
    records: list[dict] = []

    for season in seasons:
        for week in PRESEASON_WEEKS:
            response = requests.get(
                ESPN_SCOREBOARD_URL,
                params={
                    "dates": season,
                    "seasontype": 1,
                    "week": week,
                    "limit": 100,
                },
                timeout=30,
                verify=verify_tls,
            )
            response.raise_for_status()
            payload = response.json()

            for event in payload.get("events", []):
                record = build_espn_preseason_record(
                    event=event,
                    season=season,
                    fallback_week=week,
                )

                if record:
                    records.append(record)

    return records


def build_espn_preseason_record(
    *,
    event: dict[str, Any],
    season: int,
    fallback_week: int,
) -> dict[str, Any] | None:
    competitions = event.get("competitions") or []

    if not competitions:
        return None

    competition = competitions[0]
    competitors = competition.get("competitors") or []
    home_competitor = find_competitor(competitors, "home")
    away_competitor = find_competitor(competitors, "away")

    if not home_competitor or not away_competitor:
        return None

    home_team = normalize_team_abbr(
        home_competitor.get("team", {}).get("abbreviation"),
    )
    away_team = normalize_team_abbr(
        away_competitor.get("team", {}).get("abbreviation"),
    )

    if not home_team or not away_team:
        return None

    local_datetime = parse_espn_datetime(
        competition.get("date") or event.get("date"),
    )
    status = event.get("status", {}).get("type", {})
    completed = bool(status.get("completed"))
    home_score = clean_score(home_competitor.get("score"), completed)
    away_score = clean_score(away_competitor.get("score"), completed)
    venue = competition.get("venue") or {}
    week = clean_integer(event.get("week", {}).get("number")) or fallback_week

    record = {column: None for column in GAME_COLUMNS}
    record.update(
        {
            "game_id": (
                f"{season}_PRE_{week:02d}_{away_team}_{home_team}"
            ),
            "season": season,
            "game_type": "PRE",
            "week": week,
            "gameday": local_datetime.date() if local_datetime else None,
            "weekday": (
                local_datetime.strftime("%A") if local_datetime else None
            ),
            "gametime": local_datetime.time() if local_datetime else None,
            "away_team": away_team,
            "away_score": away_score,
            "home_team": home_team,
            "home_score": home_score,
            "location": (
                "Neutral" if competition.get("neutralSite") else "Home"
            ),
            "result": (
                home_score - away_score
                if home_score is not None and away_score is not None
                else None
            ),
            "total": (
                home_score + away_score
                if home_score is not None and away_score is not None
                else None
            ),
            "overtime": None,
            "div_game": None,
            "roof": "dome" if venue.get("indoor") else "outdoors",
            "temp": clean_float(event.get("weather", {}).get("temperature")),
            "stadium_id": clean_value(venue.get("id")),
            "stadium": clean_value(venue.get("fullName")),
        }
    )

    return record


def find_competitor(
    competitors: list[dict[str, Any]],
    home_away: str,
) -> dict[str, Any] | None:
    for competitor in competitors:
        if competitor.get("homeAway") == home_away:
            return competitor

    return None


def import_records(records: list[dict]) -> int:
    return bulk_upsert(
        model=Game,
        records=records,
        conflict_columns=[Game.game_id],
        update_column_names=[
            column for column in GAME_COLUMNS
            if column != "game_id"
        ],
        chunk_size=500,
    )


def import_games() -> None:
    print("Downloading and cleaning NFL schedule data...")

    records = load_game_records()

    imported_count = import_records(records)

    print(f"Successfully imported {imported_count} NFL games.")


def import_preseason_games(
    seasons: list[int],
    *,
    verify_tls: bool = True,
) -> None:
    print(f"Downloading ESPN preseason schedules for {seasons}...")

    records = load_espn_preseason_records(
        seasons,
        verify_tls=verify_tls,
    )
    imported_count = import_records(records)

    print(f"Successfully imported {imported_count} NFL preseason games.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Import NFL schedule and game data.",
    )
    parser.add_argument(
        "--preseason-only",
        action="store_true",
        help="Import ESPN preseason schedules without reloading NFLverse.",
    )
    parser.add_argument(
        "--season",
        action="append",
        type=int,
        dest="seasons",
        help="Season to import. Can be provided more than once.",
    )
    parser.add_argument(
        "--insecure-espn",
        action="store_true",
        help="Skip ESPN TLS verification for local certificate-store issues.",
    )
    arguments = parser.parse_args()

    if arguments.preseason_only:
        import_preseason_games(
            arguments.seasons or [2026],
            verify_tls=not arguments.insecure_espn,
        )
    else:
        import_games()
