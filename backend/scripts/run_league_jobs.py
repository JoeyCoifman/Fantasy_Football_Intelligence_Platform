"""Run idempotent native-league maintenance from an external scheduler."""

from __future__ import annotations

import argparse

from app.database import SessionLocal
from services.league_jobs import native_league_ids, run_league_maintenance


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--league-id", type=int, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with SessionLocal() as database:
        league_ids = [args.league_id] if args.league_id else native_league_ids(database)
        for league_id in league_ids:
            result = run_league_maintenance(database=database, league_id=league_id)
            print(f"League {league_id}: {result}")


if __name__ == "__main__":
    main()
