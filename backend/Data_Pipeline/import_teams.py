"""Import NFL team data from NFLverse into PostgreSQL."""

import nflreadpy as nfl
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from models.team import Team


TEAM_COLUMNS = [
    "team_abbr",
    "team_id",
    "team_name",
    "team_nick",
    "team_conf",
    "team_division",
    "team_color",
    "team_color2",
    "team_logo_espn",
    "team_wordmark",
    "team_logo_squared",
]


def clean_value(value):
    """Convert Polars null-compatible values into regular Python values."""
    return None if value is None else value


def load_team_records() -> list[dict]:
    """Download NFLverse teams and prepare records for PostgreSQL."""
    dataframe = nfl.load_teams()

    missing_columns = [
        column for column in TEAM_COLUMNS if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"NFLverse team data is missing columns: {missing_columns}"
        )

    records: list[dict] = []

    for row in dataframe.select(TEAM_COLUMNS).iter_rows(named=True):
        record = {
            column: clean_value(row[column])
            for column in TEAM_COLUMNS
        }
        records.append(record)

    return records


def import_teams() -> None:
    """Insert or update NFL teams in PostgreSQL."""
    records = load_team_records()

    if not records:
        print("No team records were returned by NFLverse.")
        return

    database = SessionLocal()

    try:
        statement = insert(Team).values(records)

        update_columns = {
            column: getattr(statement.excluded, column)
            for column in TEAM_COLUMNS
            if column != "team_abbr"
        }

        statement = statement.on_conflict_do_update(
            index_elements=[Team.team_abbr],
            set_=update_columns,
        )

        database.execute(statement)
        database.commit()

        print(f"Successfully imported {len(records)} NFL teams.")

    except SQLAlchemyError as error:
        database.rollback()
        print("Team import failed. Database changes were rolled back.")
        raise error

    finally:
        database.close()


if __name__ == "__main__":
    import_teams()