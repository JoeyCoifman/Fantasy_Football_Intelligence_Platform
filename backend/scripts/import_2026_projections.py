"""Import the 2026 PPR projection upload into PostgreSQL."""

from __future__ import annotations

import argparse
from typing import Any

import pandas as pd
from sqlalchemy import select

from app.database import SessionLocal
from models.player import Player
from models.player_projection_2026 import (
    PlayerProjection2026,
)
from scripts.match_2026_projections import (
    build_player_lookups,
    csv_team_to_abbreviation,
    narrow_candidates,
    normalize_name,
    normalize_name_without_suffix,
)


CSV_PATH = (
    "data/projections/"
    "2026_ppr_projections.csv"
)

SEASON = 2026
SOURCE = "2026_upload"
SCORING_FORMAT = "ppr"


# ---------------------------------------------------------------------------
# MANUAL CANONICAL PLAYER OVERRIDES
# ---------------------------------------------------------------------------

# These resolve players where the existing players table contains
# multiple records for the same real player.
MANUAL_PLAYER_ID_OVERRIDES = {
    "kendrick law": "00-0041446",
    "seydou traore": "00-0041579",
}


# ---------------------------------------------------------------------------
# VALUE HELPERS
# ---------------------------------------------------------------------------


def clean_float(
    value: Any,
) -> float | None:
    """Convert CSV value to float while safely handling blank/NaN values."""

    if pd.isna(
        value
    ):
        return None

    try:
        return float(
            value
        )

    except (
        TypeError,
        ValueError,
    ):
        return None


def clean_int(
    value: Any,
) -> int | None:
    """Convert CSV value to integer while safely handling blank/NaN values."""

    if pd.isna(
        value
    ):
        return None

    try:
        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError,
    ):
        return None


def clean_string(
    value: Any,
) -> str | None:
    """Convert CSV value into a clean optional string."""

    if pd.isna(
        value
    ):
        return None

    result = str(
        value
    ).strip()

    if not result:
        return None

    return result


# ---------------------------------------------------------------------------
# PLAYER RESOLUTION
# ---------------------------------------------------------------------------


def resolve_player(
    *,
    csv_name: str,
    csv_position: str,
    csv_team: str | None,
    exact_lookup: dict[
        str,
        dict[str, Player],
    ],
    suffix_lookup: dict[
        str,
        dict[str, Player],
    ],
    player_by_id: dict[
        str,
        Player,
    ],
) -> Player | None:
    """Resolve one projection row to a canonical NFL player."""

    normalized_name = normalize_name(
        csv_name
    )

    # ---------------------------------------------------------------
    # MANUAL OVERRIDE
    # ---------------------------------------------------------------

    manual_player_id = (
        MANUAL_PLAYER_ID_OVERRIDES.get(
            normalized_name
        )
    )

    if manual_player_id:
        return player_by_id.get(
            manual_player_id
        )

    # ---------------------------------------------------------------
    # EXACT NAME MATCH
    # ---------------------------------------------------------------

    candidates = list(
        exact_lookup.get(
            normalized_name,
            {},
        ).values()
    )

    # ---------------------------------------------------------------
    # SUFFIX-INSENSITIVE FALLBACK
    # ---------------------------------------------------------------

    if not candidates:
        suffix_name = (
            normalize_name_without_suffix(
                csv_name
            )
        )

        candidates = list(
            suffix_lookup.get(
                suffix_name,
                {},
            ).values()
        )

    # ---------------------------------------------------------------
    # POSITION / TEAM FILTER
    # ---------------------------------------------------------------

    candidates = narrow_candidates(
        candidates=candidates,
        csv_position=csv_position,
        csv_team=csv_team,
    )

    if len(
        candidates
    ) == 1:
        return candidates[0]

    return None


# ---------------------------------------------------------------------------
# PROJECTION UPSERT
# ---------------------------------------------------------------------------


def find_existing_projection(
    *,
    database,
    player_id: str,
) -> PlayerProjection2026 | None:
    """Return an existing projection row for this player/source/format."""

    statement = (
        select(
            PlayerProjection2026
        )
        .where(
            PlayerProjection2026.player_id
            == player_id,
            PlayerProjection2026.season
            == SEASON,
            PlayerProjection2026.source
            == SOURCE,
            PlayerProjection2026.scoring_format
            == SCORING_FORMAT,
        )
        .limit(1)
    )

    return database.scalar(
        statement
    )


def apply_projection_values(
    *,
    projection: PlayerProjection2026,
    row,
    player: Player,
) -> None:
    """Populate one projection model from one 2026 upload row."""

    projection.player_id = (
        player.gsis_id
    )

    projection.season = (
        SEASON
    )

    projection.source = (
        SOURCE
    )

    projection.scoring_format = (
        SCORING_FORMAT
    )

    projection.overall_rank = (
        clean_int(
            row["Rank"]
        )
    )

    projection.tier = (
        clean_int(
            row["Tier"]
        )
    )

    projection.position = (
        clean_string(
            row["Pos"]
        )
    )

    projection.position_rank = (
        clean_string(
            row["Pos Rank"]
        )
    )

    projection.adp = (
        clean_float(
            row["ADP"]
        )
    )

    projection.projected_ppg = (
        clean_float(
            row["PPG Proj (PPR)"]
        )
    )

    projection.previous_season_ppg = (
        clean_float(
            row["PPG 2025 (PPR)"]
        )
    )

    projection.age = (
        clean_float(
            row["Age"]
        )
    )

    projection.adp_difference = (
        clean_float(
            row["ADP Diff"]
        )
    )


# ---------------------------------------------------------------------------
# IMPORT
# ---------------------------------------------------------------------------


def import_projections(
    *,
    dry_run: bool,
) -> None:
    """Import or dry-run the 2026 PPR projection dataset."""

    dataframe = pd.read_csv(
        CSV_PATH
    )

    database = SessionLocal()

    try:
        players = list(
            database.scalars(
                select(
                    Player
                )
            ).all()
        )

        player_by_id = {
            player.gsis_id: player
            for player in players
        }

        (
            exact_lookup,
            suffix_lookup,
        ) = build_player_lookups(
            players
        )

        inserted = 0
        updated = 0
        skipped = 0

        unmatched: list[
            dict[str, str]
        ] = []

        print()
        print(
            "========================================"
        )

        if dry_run:
            print(
                "2026 PROJECTION IMPORT — DRY RUN"
            )
        else:
            print(
                "2026 PROJECTION IMPORT"
            )

        print(
            "========================================"
        )
        print()

        for _, row in (
            dataframe.iterrows()
        ):
            csv_name = str(
                row["Player"]
            ).strip()

            csv_position = str(
                row["Pos"]
            ).strip().upper()

            csv_team_raw = str(
                row["Team"]
            ).strip()

            csv_team = (
                csv_team_to_abbreviation(
                    csv_team_raw
                )
            )

            player = resolve_player(
                csv_name=csv_name,
                csv_position=(
                    csv_position
                ),
                csv_team=csv_team,
                exact_lookup=(
                    exact_lookup
                ),
                suffix_lookup=(
                    suffix_lookup
                ),
                player_by_id=(
                    player_by_id
                ),
            )

            if player is None:
                skipped += 1

                unmatched.append(
                    {
                        "name": (
                            csv_name
                        ),
                        "position": (
                            csv_position
                        ),
                        "team": (
                            csv_team_raw
                        ),
                    }
                )

                continue

            existing = (
                find_existing_projection(
                    database=database,
                    player_id=(
                        player.gsis_id
                    ),
                )
            )

            if existing:
                projection = existing
                updated += 1

            else:
                projection = (
                    PlayerProjection2026()
                )

                database.add(
                    projection
                )

                inserted += 1

            apply_projection_values(
                projection=projection,
                row=row,
                player=player,
            )

        # -----------------------------------------------------------
        # OUTPUT REPORT
        # -----------------------------------------------------------

        print(
            f"CSV rows:      {len(dataframe)}"
        )

        print(
            f"Inserted:      {inserted}"
        )

        print(
            f"Updated:       {updated}"
        )

        print(
            f"Skipped:       {skipped}"
        )

        processed = (
            inserted
            + updated
        )

        percentage = (
            processed
            / len(dataframe)
            * 100
        )

        print(
            f"Import rate:   {percentage:.2f}%"
        )

        print()

        if unmatched:
            print(
                "SKIPPED / UNMATCHED PLAYERS"
            )
            print(
                "----------------------------------------"
            )

            for player in unmatched:
                print(
                    f"{player['name']} | "
                    f"{player['position']} | "
                    f"{player['team']}"
                )

            print()

        # -----------------------------------------------------------
        # DRY RUN / COMMIT
        # -----------------------------------------------------------

        if dry_run:
            database.rollback()

            print(
                "DRY RUN COMPLETE."
            )

            print(
                "No database changes were saved."
            )

        else:
            database.commit()

            print(
                "IMPORT COMPLETE."
            )

            print(
                f"{processed} projections were "
                "saved to PostgreSQL."
            )

    except Exception:
        database.rollback()
        raise

    finally:
        database.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    """Command-line entry point."""

    parser = argparse.ArgumentParser(
        description=(
            "Import the Fantasy IQ "
            "2026 PPR projection upload."
        )
    )

    parser.add_argument(
        "--commit",
        action="store_true",
        help=(
            "Actually save projections. "
            "Without --commit the importer "
            "runs in dry-run mode."
        ),
    )

    args = parser.parse_args()

    import_projections(
        dry_run=(
            not args.commit
        )
    )


if __name__ == "__main__":
    main()