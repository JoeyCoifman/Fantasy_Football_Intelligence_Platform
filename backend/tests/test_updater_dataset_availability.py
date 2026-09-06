"""Tests for unpublished current-season dataset handling."""

import os
import unittest
from unittest.mock import Mock, patch

import requests

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://user:password@localhost:5432/test_database",
)

from Data_Pipeline.exceptions import DatasetNotAvailableYetError
from Data_Pipeline import updater
from Data_Pipeline.loaders import plays, weekly_stats


class ResponseStub:
    """Small HTTP response test double."""

    def __init__(self, status_code: int):
        self.status_code = status_code


class DatasetAvailabilityTests(unittest.TestCase):
    def test_current_season_weekly_stats_404_is_skipped(self):
        with patch.object(
            weekly_stats,
            "determine_current_nfl_season",
            return_value=2026,
        ), patch.object(
            weekly_stats.requests,
            "head",
            return_value=ResponseStub(404),
        ):
            with self.assertRaises(DatasetNotAvailableYetError):
                weekly_stats.ensure_weekly_stats_dataset_available(2026)

    def test_current_season_play_by_play_404_is_skipped(self):
        with patch.object(
            plays,
            "determine_current_nfl_season",
            return_value=2026,
        ), patch.object(
            plays.requests,
            "head",
            return_value=ResponseStub(404),
        ):
            with self.assertRaises(DatasetNotAvailableYetError):
                plays.ensure_play_by_play_dataset_available(2026)

    def test_historical_weekly_stats_404_is_failed(self):
        with patch.object(
            weekly_stats,
            "determine_current_nfl_season",
            return_value=2026,
        ), patch.object(
            weekly_stats.requests,
            "head",
            return_value=ResponseStub(404),
        ):
            with self.assertRaises(ConnectionError):
                weekly_stats.ensure_weekly_stats_dataset_available(2025)

    def test_skipped_step_does_not_retry(self):
        step_function = Mock(
            side_effect=DatasetNotAvailableYetError(
                "Current-season data is unavailable."
            )
        )

        with patch.object(updater, "save_sync_step") as save_sync_step:
            result = updater.run_step(
                name="Weekly player statistics",
                function=step_function,
                run_id=42,
                max_attempts=3,
                retry_delay_seconds=0,
            )

        self.assertEqual(step_function.call_count, 1)
        self.assertEqual(result.status, "SKIPPED")
        self.assertTrue(result.success)
        save_sync_step.assert_called_once()

    def test_transient_network_error_retries(self):
        step_function = Mock(
            side_effect=[
                requests.Timeout("temporary timeout"),
                15,
            ]
        )

        with patch.object(updater, "save_sync_step"):
            result = updater.run_step(
                name="Weekly player statistics",
                function=step_function,
                run_id=42,
                max_attempts=3,
                retry_delay_seconds=0,
            )

        self.assertEqual(step_function.call_count, 2)
        self.assertEqual(result.status, "SUCCESS")
        self.assertEqual(result.records_processed, 15)

    def test_historical_404_step_becomes_failed(self):
        step_function = Mock(
            side_effect=ConnectionError("Historical dataset was not found.")
        )

        with patch.object(updater, "save_sync_step"):
            result = updater.run_step(
                name="Weekly player statistics",
                function=step_function,
                run_id=42,
                max_attempts=1,
                retry_delay_seconds=0,
            )

        self.assertEqual(result.status, "FAILED")
        self.assertFalse(result.success)

    def test_final_status_success_with_skipped(self):
        results = [
            updater.UpdateStepResult("Weekly", "SKIPPED", 0.1),
            updater.UpdateStepResult("Play-by-play", "SUCCESS", 0.2),
        ]

        self.assertEqual(
            updater.determine_final_run_status(results),
            "SUCCESS",
        )

    def test_final_status_partial_with_success_and_failed(self):
        results = [
            updater.UpdateStepResult("Weekly", "SUCCESS", 0.1),
            updater.UpdateStepResult("Play-by-play", "FAILED", 0.2),
        ]

        self.assertEqual(
            updater.determine_final_run_status(results),
            "PARTIAL",
        )

    def test_final_status_failed_when_all_failed(self):
        results = [
            updater.UpdateStepResult("Weekly", "FAILED", 0.1),
            updater.UpdateStepResult("Play-by-play", "FAILED", 0.2),
        ]

        self.assertEqual(
            updater.determine_final_run_status(results),
            "FAILED",
        )

    def test_existing_weekly_stats_data_is_unchanged_when_skipped(self):
        with patch.object(
            weekly_stats,
            "ensure_weekly_stats_dataset_available",
            side_effect=DatasetNotAvailableYetError(
                "Current-season data is unavailable."
            ),
        ), patch.object(
            weekly_stats.nfl,
            "load_player_stats",
        ) as load_player_stats, patch.object(
            weekly_stats,
            "load_reference_data",
        ) as load_reference_data, patch.object(
            weekly_stats,
            "bulk_upsert",
        ) as bulk_upsert:
            with self.assertRaises(DatasetNotAvailableYetError):
                weekly_stats.import_weekly_stats(seasons=[2026])

        load_player_stats.assert_not_called()
        load_reference_data.assert_not_called()
        bulk_upsert.assert_not_called()


if __name__ == "__main__":
    unittest.main()
