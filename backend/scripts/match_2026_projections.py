"""Dry-run matcher for the 2026 PPR projection upload."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd
from sqlalchemy import select

from app.database import SessionLocal
from models.player import Player


CSV_PATH = "data/projections/2026_ppr_projections.csv"


TEAM_NAME_TO_ABBR = {
    "Arizona Cardinals": "ARI",
    "Atlanta Falcons": "ATL",
    "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR",
    "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN",
    "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN",
    "Detroit Lions": "DET",
    "Green Bay Packers": "GB",
    "Houston Texans": "HOU",
    "Indianapolis Colts": "IND",
    "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV",
    "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LAR",
    "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN",
    "New England Patriots": "NE",
    "New Orleans Saints": "NO",
    "New York Giants": "NYG",
    "New York Jets": "NYJ",
    "Philadelphia Eagles": "PHI",
    "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF",
    "Seattle Seahawks": "SEA",
    "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN",
    "Washington Commanders": "WAS",
    "FA": "FA",
}


def normalize_name(
    value: str | None,
) -> str:
    """Normalize player names for matching."""

    if not value:
        return ""

    normalized = unicodedata.normalize(
        "NFKD",
        value,
    )

    normalized = "".join(
        character
        for character in normalized
        if not unicodedata.combining(
            character
        )
    )

    normalized = normalized.lower().strip()

    normalized = re.sub(
        r"[^a-z0-9 ]",
        "",
        normalized,
    )

    normalized = re.sub(
        r"\s+",
        " ",
        normalized,
    )

    return normalized


def normalize_name_without_suffix(
    value: str | None,
) -> str:
    """Normalize a player name while ignoring common suffixes."""

    normalized = normalize_name(
        value
    )

    if not normalized:
        return ""

    suffixes = {
        "jr",
        "sr",
        "ii",
        "iii",
        "iv",
        "v",
    }

    parts = normalized.split()

    if (
        parts
        and parts[-1] in suffixes
    ):
        parts = parts[:-1]

    return " ".join(
        parts
    )


def csv_team_to_abbreviation(
    value: str | None,
) -> str | None:
    """Convert the projection upload's team name into NFL abbreviation."""

    if not value:
        return None

    value = str(
        value
    ).strip()

    if not value:
        return None

    if value.upper() == "FA":
        return "FA"

    return TEAM_NAME_TO_ABBR.get(
        value,
        value.upper(),
    )


def add_lookup_player(
    lookup: dict[
        str,
        dict[str, Player],
    ],
    *,
    key: str,
    player: Player,
) -> None:
    """
    Add a player to a lookup without creating duplicate candidates.

    gsis_id is used as the unique identity.
    """

    if not key:
        return

    lookup.setdefault(
        key,
        {},
    )[player.gsis_id] = player


def build_player_lookups(
    players: list[Player],
) -> tuple[
    dict[str, dict[str, Player]],
    dict[str, dict[str, Player]],
]:
    """Build exact-name and suffix-insensitive player lookups."""

    exact_lookup: dict[
        str,
        dict[str, Player],
    ] = {}

    suffix_lookup: dict[
        str,
        dict[str, Player],
    ] = {}

    for player in players:
        possible_names = {
            player.display_name,
            player.short_name,
            player.football_name,
        }

        if (
            player.first_name
            and player.last_name
        ):
            possible_names.add(
                f"{player.first_name} "
                f"{player.last_name}"
            )

        if (
            player.common_first_name
            and player.last_name
        ):
            possible_names.add(
                f"{player.common_first_name} "
                f"{player.last_name}"
            )

        for name in possible_names:
            exact_key = normalize_name(
                name
            )

            suffix_key = (
                normalize_name_without_suffix(
                    name
                )
            )

            add_lookup_player(
                exact_lookup,
                key=exact_key,
                player=player,
            )

            add_lookup_player(
                suffix_lookup,
                key=suffix_key,
                player=player,
            )

    return (
        exact_lookup,
        suffix_lookup,
    )


def narrow_candidates(
    *,
    candidates: list[Player],
    csv_position: str,
    csv_team: str | None,
) -> list[Player]:
    """Narrow candidates using position and current team."""

    position_candidates = [
        player
        for player in candidates
        if (
            not player.position
            or player.position.upper()
            == csv_position
        )
    ]

    if position_candidates:
        candidates = (
            position_candidates
        )

    if (
        csv_team
        and csv_team != "FA"
    ):
        team_candidates = [
            player
            for player in candidates
            if (
                player.latest_team
                and player.latest_team.upper()
                == csv_team
            )
        ]

        if team_candidates:
            candidates = (
                team_candidates
            )

    return candidates


def main() -> None:
    """Compare the 2026 upload names with existing NFL players."""

    dataframe = pd.read_csv(
        CSV_PATH
    )

    database = SessionLocal()

    try:
        players = list(
            database.scalars(
                select(Player)
            ).all()
        )

        (
            exact_lookup,
            suffix_lookup,
        ) = build_player_lookups(
            players
        )

        matched = []
        ambiguous = []
        unmatched = []

        for _, row in (
            dataframe.iterrows()
        ):
            csv_name = str(
                row["Player"]
            ).strip()

            csv_team_raw = str(
                row["Team"]
            ).strip()

            csv_team = (
                csv_team_to_abbreviation(
                    csv_team_raw
                )
            )

            csv_position = str(
                row["Pos"]
            ).strip().upper()

            exact_key = (
                normalize_name(
                    csv_name
                )
            )

            candidate_map = (
                exact_lookup.get(
                    exact_key,
                    {},
                )
            )

            candidates = list(
                candidate_map.values()
            )

            # If exact matching fails, try ignoring Jr./Sr./II/etc.
            if not candidates:
                suffix_key = (
                    normalize_name_without_suffix(
                        csv_name
                    )
                )

                candidates = list(
                    suffix_lookup.get(
                        suffix_key,
                        {},
                    ).values()
                )

            candidates = (
                narrow_candidates(
                    candidates=candidates,
                    csv_position=(
                        csv_position
                    ),
                    csv_team=csv_team,
                )
            )

            if len(candidates) == 1:
                player = candidates[0]

                matched.append(
                    {
                        "csv_name": (
                            csv_name
                        ),
                        "csv_team": (
                            csv_team
                        ),
                        "csv_position": (
                            csv_position
                        ),
                        "gsis_id": (
                            player.gsis_id
                        ),
                        "database_name": (
                            player.display_name
                        ),
                        "database_team": (
                            player.latest_team
                        ),
                    }
                )

            elif len(candidates) > 1:
                ambiguous.append(
                    {
                        "csv_name": (
                            csv_name
                        ),
                        "csv_team": (
                            csv_team
                        ),
                        "csv_position": (
                            csv_position
                        ),
                        "candidate_count": (
                            len(candidates)
                        ),
                        "candidates": [
                            (
                                player.gsis_id,
                                player.display_name,
                                player.position,
                                player.latest_team,
                            )
                            for player
                            in candidates
                        ],
                    }
                )

            else:
                unmatched.append(
                    {
                        "csv_name": (
                            csv_name
                        ),
                        "csv_team": (
                            csv_team
                        ),
                        "csv_team_raw": (
                            csv_team_raw
                        ),
                        "csv_position": (
                            csv_position
                        ),
                    }
                )

        print()
        print(
            "========================================"
        )
        print(
            "2026 PROJECTION MATCH REPORT"
        )
        print(
            "========================================"
        )

        print(
            f"CSV rows:      {len(dataframe)}"
        )

        print(
            f"Matched:       {len(matched)}"
        )

        print(
            f"Ambiguous:     {len(ambiguous)}"
        )

        print(
            f"Unmatched:     {len(unmatched)}"
        )

        match_percentage = (
            len(matched)
            / len(dataframe)
            * 100
        )

        print(
            f"Match rate:    {match_percentage:.2f}%"
        )

        print()

        if unmatched:
            print(
                "UNMATCHED PLAYERS"
            )
            print(
                "----------------------------------------"
            )

            for player in unmatched:
                print(
                    f"{player['csv_name']} | "
                    f"{player['csv_position']} | "
                    f"{player['csv_team_raw']} "
                    f"({player['csv_team']})"
                )

            print()

        if ambiguous:
            print(
                "AMBIGUOUS PLAYERS"
            )
            print(
                "----------------------------------------"
            )

            for player in ambiguous:
                print(
                    f"{player['csv_name']} | "
                    f"{player['csv_position']} | "
                    f"{player['csv_team']}"
                )

                for candidate in (
                    player["candidates"]
                ):
                    print(
                        f"    {candidate}"
                    )

            print()

        print(
            "Dry run complete. "
            "No database changes were made."
        )

    finally:
        database.close()


if __name__ == "__main__":
    main()