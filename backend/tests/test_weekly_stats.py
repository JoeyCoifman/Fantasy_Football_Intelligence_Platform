"""Tests for the weekly fantasy stats ETL loader."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://user:password@localhost:5432/test_database",
)

import polars as pl

from Data_Pipeline.loaders import weekly_stats


def source_row(**overrides):
    """Build a complete NFLverse-like weekly stats row."""
    row = {
        "player_id": "00-0000001",
        "season": 2025,
        "week": 1,
        "season_type": "REG",
        "team": "BUF",
        "opponent_team": "MIA",
        "position": "QB",
        "attempts": 30,
        "completions": 20,
        "passing_yards": 250,
        "passing_tds": 2,
        "interceptions": 1,
        "passing_air_yards": 275.5,
        "passing_first_downs": 12,
        "passing_epa": 4.2,
        "passing_cpoe": 1.5,
        "carries": 4,
        "rushing_yards": 18,
        "rushing_tds": 0,
        "rushing_first_downs": 1,
        "rushing_epa": 0.8,
        "targets": 0,
        "receptions": 0,
        "receiving_yards": 0,
        "receiving_tds": 0,
        "receiving_air_yards": 0,
        "receiving_yards_after_catch": 0,
        "receiving_first_downs": 0,
        "receiving_epa": 0,
        "target_share": None,
        "air_yards_share": None,
        "wopr": None,
        "fantasy_points": 20.8,
        "fantasy_points_ppr": 20.8,
    }
    row.update(overrides)
    return row


class WeeklyStatsLoaderTests(unittest.TestCase):
    def setUp(self):
        self.reference_data = weekly_stats.ReferenceData(
            player_ids={"00-0000001"},
            team_abbreviations={"BUF", "MIA"},
            game_ids_by_matchup={
                (2025, 1, "BUF", "MIA"): "2025_01_BUF_MIA",
                (2025, 1, "MIA", "BUF"): "2025_01_BUF_MIA",
            },
        )

    def test_validate_source_columns_accepts_interceptions_alias(self):
        columns = list(source_row().keys())

        resolved = weekly_stats.validate_source_columns(columns)

        self.assertEqual(resolved["passing_interceptions"], "interceptions")

    def test_validate_source_columns_reports_missing_required_columns(self):
        columns = [
            column
            for column in source_row().keys()
            if column != "player_id"
        ]

        with self.assertRaises(ValueError) as error:
            weekly_stats.validate_source_columns(columns)

        self.assertIn("player_id", str(error.exception))

    def test_build_record_derives_game_id_and_cleans_values(self):
        row = source_row(passing_yards="250.5", completions="20")
        resolved = weekly_stats.validate_source_columns(list(row.keys()))
        summary = weekly_stats.TransformSummary(source_rows=1)

        record = weekly_stats.build_record(
            row=row,
            resolved_columns=resolved,
            reference_data=self.reference_data,
            summary=summary,
        )

        self.assertIsNotNone(record)
        self.assertEqual(record["game_id"], "2025_01_BUF_MIA")
        self.assertEqual(record["completions"], 20)
        self.assertEqual(record["passing_yards"], 250.5)
        self.assertEqual(record["passing_interceptions"], 1)
        self.assertEqual(summary.valid_records, 1)

    def test_build_record_imports_optional_kicker_columns(self):
        row = source_row(
            position="K",
            fantasy_points=0.0,
            fantasy_points_ppr=0.0,
            field_goals_made="3",
            field_goals_attempted="4",
            fg_made_40_49="1",
            fg_made_50_59="1",
            extra_points_made="2",
            extra_points_attempted="2",
        )
        resolved = weekly_stats.validate_source_columns(list(row.keys()))
        summary = weekly_stats.TransformSummary(source_rows=1)

        record = weekly_stats.build_record(
            row=row,
            resolved_columns=resolved,
            reference_data=self.reference_data,
            summary=summary,
        )

        self.assertIsNotNone(record)
        self.assertEqual(record["kicking_fg_made"], 3)
        self.assertEqual(record["kicking_fg_attempts"], 4)
        self.assertEqual(record["kicking_fg_made_40_49"], 1)
        self.assertEqual(record["kicking_fg_made_50_59"], 1)
        self.assertEqual(record["kicking_xp_made"], 2)
        self.assertEqual(record["kicking_xp_attempts"], 2)
        self.assertEqual(record["fantasy_points"], 14.0)
        self.assertEqual(record["fantasy_points_ppr"], 14.0)

    def test_build_record_rejects_unknown_player(self):
        row = source_row(player_id="00-9999999")
        resolved = weekly_stats.validate_source_columns(list(row.keys()))
        summary = weekly_stats.TransformSummary(source_rows=1)

        record = weekly_stats.build_record(
            row=row,
            resolved_columns=resolved,
            reference_data=self.reference_data,
            summary=summary,
        )

        self.assertIsNone(record)
        self.assertEqual(summary.skipped_unknown_player_id, 1)

    def test_build_record_rejects_unmatched_game(self):
        row = source_row(week=2)
        resolved = weekly_stats.validate_source_columns(list(row.keys()))
        summary = weekly_stats.TransformSummary(source_rows=1)

        record = weekly_stats.build_record(
            row=row,
            resolved_columns=resolved,
            reference_data=self.reference_data,
            summary=summary,
        )

        self.assertIsNone(record)
        self.assertEqual(summary.skipped_missing_game_id, 1)

    def test_load_weekly_stat_records_uses_mocked_nflverse_data(self):
        dataframe = pl.DataFrame([source_row()])

        with patch.object(
            weekly_stats.nfl,
            "load_player_stats",
            return_value=dataframe,
        ), patch.object(
            weekly_stats,
            "ensure_weekly_stats_dataset_available",
        ):
            records, summary = weekly_stats.load_weekly_stat_records(
                seasons=[2025],
                reference_data=self.reference_data,
            )

        self.assertEqual(len(records), 1)
        self.assertEqual(summary.source_rows, 1)
        self.assertEqual(summary.valid_records, 1)

    def test_dry_run_does_not_call_bulk_upsert(self):
        summary = weekly_stats.TransformSummary(source_rows=1, valid_records=1)

        with patch.object(
            weekly_stats,
            "load_weekly_stat_records",
            return_value=([{"player_id": "00-0000001"}], summary),
        ), patch.object(weekly_stats, "bulk_upsert") as bulk_upsert:
            imported_count = weekly_stats.import_weekly_stats(
                seasons=[2025],
                dry_run=True,
            )

        self.assertEqual(imported_count, 0)
        bulk_upsert.assert_not_called()


if __name__ == "__main__":
    unittest.main()
