"""Import NFL team data from NFLverse into PostgreSQL."""

import nflreadpy as nfl

from Data_Pipeline.utils import bulk_upsert, clean_value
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


def load_team_records() -> list[dict]:
    """Download and transform NFLverse team records."""
    dataframe = nfl.load_teams()

    missing_columns = [
        column for column in TEAM_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"NFLverse team data is missing columns: {missing_columns}"
        )

    return [
        {
            column: clean_value(row[column])
            for column in TEAM_COLUMNS
        }
        for row in dataframe.select(TEAM_COLUMNS).iter_rows(named=True)
    ]


def import_teams() -> None:
    """Insert or update NFL teams."""
    records = load_team_records()

    imported_count = bulk_upsert(
        model=Team,
        records=records,
        conflict_columns=[Team.team_abbr],
        update_column_names=[
            column for column in TEAM_COLUMNS
            if column != "team_abbr"
        ],
        chunk_size=100,
    )

    print(f"Successfully imported {imported_count} NFL teams.")


if __name__ == "__main__":
    import_teams()
