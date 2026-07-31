"""Inspect NFLverse datasets before designing the PostgreSQL schema."""

import nflreadpy as nfl


def inspect_dataset(name: str, dataframe) -> None:
    """Print basic information about an NFLverse Polars DataFrame."""
    print(f"\n{'=' * 60}")
    print(name)
    print(f"{'=' * 60}")
    print(f"Rows: {dataframe.height}")
    print(f"Columns: {dataframe.width}")
    print("\nColumn names:")
    
    for column in dataframe.columns:
        print(f"- {column}")

    print("\nFirst five rows:")
    print(dataframe.head(5))


def main() -> None:
    players = nfl.load_players()
    teams = nfl.load_teams()
    schedules = nfl.load_schedules()

    weekly_stats = nfl.load_player_stats(
        seasons=[2025],
        summary_level="week",
    )

    inspect_dataset("PLAYERS", players)
    inspect_dataset("TEAMS", teams)
    inspect_dataset("SCHEDULES", schedules)
    inspect_dataset("WEEKLY PLAYER STATS", weekly_stats)

if __name__ == "__main__":
    main()