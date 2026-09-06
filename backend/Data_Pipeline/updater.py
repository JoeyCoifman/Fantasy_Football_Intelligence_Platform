"""Master data updater for the fantasy football platform."""

from __future__ import annotations

import argparse
import sys
import time
import traceback
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import select

from app.database import SessionLocal
from app.job_lock import serialized_job
from Data_Pipeline.exceptions import DatasetNotAvailableYetError
from Data_Pipeline.loaders.games import (
    import_games,
    import_preseason_games,
)
from Data_Pipeline.loaders.players import import_players
from Data_Pipeline.loaders.plays import load_plays
from Data_Pipeline.loaders.teams import import_teams
from Data_Pipeline.loaders.weekly_stats import import_weekly_stats
from models.data_sync_run import DataSyncRun, DataSyncStep


DEFAULT_PLAY_BATCH_SIZE = 100
DEFAULT_WEEKLY_BATCH_SIZE = 500
DEFAULT_STALE_RUN_MINUTES = 180

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_RETRY_DELAY_SECONDS = 5


VALID_MODES = (
    "full",
    "scores",
    "stats",
    "weekly-stats",
    "play-by-play",
    "rosters",
)


@dataclass
class UpdateStepResult:
    """Final result of one data-update step."""

    name: str
    status: str
    duration_seconds: float
    records_processed: int | None = None
    error_message: str | None = None

    @property
    def success(self) -> bool:
        return self.status in {"SUCCESS", "SKIPPED"}


@dataclass
class UpdateSelection:
    """Datasets included in one updater mode."""

    include_teams: bool
    include_players: bool
    include_games: bool
    include_preseason: bool
    include_weekly_stats: bool
    include_plays: bool


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def determine_nfl_season(today: date | None = None) -> int:
    """
    Determine the NFL season year from the current date.

    January and February belong to the season that began during
    the previous calendar year. March onward uses the current year.
    """
    current_date = today or date.today()

    if current_date.month <= 2:
        return current_date.year - 1

    return current_date.year


def get_mode_selection(mode: str) -> UpdateSelection:
    """Return the datasets included in the selected updater mode."""
    normalized_mode = mode.strip().lower()

    if normalized_mode == "full":
        return UpdateSelection(
            include_teams=True,
            include_players=True,
            include_games=True,
            include_preseason=True,
            include_weekly_stats=True,
            include_plays=True,
        )

    if normalized_mode == "scores":
        return UpdateSelection(
            include_teams=False,
            include_players=False,
            include_games=True,
            include_preseason=True,
            include_weekly_stats=False,
            include_plays=False,
        )

    if normalized_mode in {"stats", "weekly-stats", "play-by-play"}:
        return UpdateSelection(
            include_teams=False,
            include_players=False,
            include_games=False,
            include_preseason=False,
            include_weekly_stats=normalized_mode != "play-by-play",
            include_plays=normalized_mode != "weekly-stats",
        )

    if normalized_mode == "rosters":
        return UpdateSelection(
            include_teams=True,
            include_players=True,
            include_games=False,
            include_preseason=False,
            include_weekly_stats=False,
            include_plays=False,
        )

    raise ValueError(
        f"Unsupported updater mode: {mode}. "
        f"Valid modes are: {', '.join(VALID_MODES)}."
    )


def check_for_active_sync_run(
    *,
    stale_after_minutes: int,
    lock_acquired: bool = False,
) -> None:
    """
    Recover bookkeeping left by an interrupted updater.

    The caller's advisory lock is authoritative. Without that lock, retain
    the legacy age check for callers using this helper directly.
    """
    database = SessionLocal()

    try:
        active_run = database.scalar(
            select(DataSyncRun)
            .where(DataSyncRun.status == "RUNNING")
            .order_by(DataSyncRun.started_at.desc())
            .limit(1)
        )

        if active_run is None:
            return

        current_time = utc_now()
        started_at = active_run.started_at

        if started_at.tzinfo is None:
            started_at = started_at.replace(
                tzinfo=timezone.utc,
            )

        run_age = current_time - started_at
        stale_threshold = timedelta(
            minutes=stale_after_minutes,
        )

        if run_age <= stale_threshold and not lock_acquired:
            age_minutes = run_age.total_seconds() / 60

            raise RuntimeError(
                "Another data update is already running. "
                f"Run ID {active_run.id} began approximately "
                f"{age_minutes:.1f} minutes ago."
            )

        active_run.status = "FAILED"
        active_run.finished_at = current_time
        active_run.duration_seconds = (
            current_time - started_at
        ).total_seconds()
        active_run.failed_steps = max(
            active_run.failed_steps,
            1,
        )
        active_run.error_message = (
            "An interrupted updater left this run marked RUNNING. "
            "It was marked FAILED before the next update began."
        )

        database.commit()

        print(
            f"Marked stale sync run {active_run.id} as FAILED."
        )

    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def create_sync_run(
    *,
    season: int,
    total_steps: int,
) -> int:
    """Create a top-level updater run and return its database ID."""
    database = SessionLocal()

    try:
        sync_run = DataSyncRun(
            season=season,
            status="RUNNING",
            started_at=utc_now(),
            finished_at=None,
            duration_seconds=None,
            total_steps=total_steps,
            successful_steps=0,
            failed_steps=0,
            error_message=None,
        )

        database.add(sync_run)
        database.commit()
        database.refresh(sync_run)

        return sync_run.id

    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def count_step_statuses(
    results: list[UpdateStepResult],
) -> tuple[int, int, int]:
    """Return SUCCESS, SKIPPED, and FAILED result counts."""
    successful_steps = sum(
        1
        for result in results
        if result.status == "SUCCESS"
    )
    skipped_steps = sum(
        1
        for result in results
        if result.status == "SKIPPED"
    )
    failed_steps = sum(
        1
        for result in results
        if result.status == "FAILED"
    )

    return successful_steps, skipped_steps, failed_steps


def determine_final_run_status(
    results: list[UpdateStepResult],
) -> str:
    """Determine the top-level sync-run status from step statuses."""
    successful_steps, skipped_steps, failed_steps = count_step_statuses(
        results
    )

    if failed_steps == 0:
        return "SUCCESS"

    if successful_steps == 0 and skipped_steps == 0:
        return "FAILED"

    return "PARTIAL"


def save_sync_step(
    *,
    run_id: int,
    result: UpdateStepResult,
    started_at: datetime,
    finished_at: datetime,
) -> None:
    """Save one completed updater step to the database."""
    database = SessionLocal()

    try:
        sync_step = DataSyncStep(
            run_id=run_id,
            step_name=result.name,
            status=result.status,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=result.duration_seconds,
            records_processed=result.records_processed,
            error_message=result.error_message,
        )

        database.add(sync_step)
        database.commit()

    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def finish_sync_run(
    *,
    run_id: int,
    results: list[UpdateStepResult],
    started_at: datetime,
) -> None:
    """Complete the top-level updater run."""
    database = SessionLocal()

    try:
        sync_run = database.get(
            DataSyncRun,
            run_id,
        )

        if sync_run is None:
            raise RuntimeError(
                f"Data sync run {run_id} could not be found."
            )

        finished_at = utc_now()

        (
            successful_steps,
            _skipped_steps,
            failed_steps,
        ) = count_step_statuses(
            results
        )

        status = determine_final_run_status(results)

        error_messages = [
            f"{result.name}: {result.error_message}"
            for result in results
            if result.status == "FAILED" and result.error_message
        ]

        sync_run.status = status
        sync_run.finished_at = finished_at
        sync_run.duration_seconds = (
            finished_at - started_at
        ).total_seconds()
        sync_run.successful_steps = successful_steps
        sync_run.failed_steps = failed_steps
        sync_run.error_message = (
            "\n".join(error_messages)
            if error_messages
            else None
        )

        database.commit()

    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def run_step(
    *,
    name: str,
    function: Callable[[], int | None],
    run_id: int,
    max_attempts: int,
    retry_delay_seconds: int,
) -> UpdateStepResult:
    """
    Run one updater step with retries and save its final result.

    Retry delays increase after each failure. For example, with a base
    delay of five seconds, retries wait five seconds and then ten seconds.
    """
    print()
    print("=" * 72)
    print(f"Starting: {name}")
    print("=" * 72)

    started_at = utc_now()
    timer_started = time.perf_counter()

    result: UpdateStepResult | None = None
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            print(
                f"Attempt {attempt} of {max_attempts}: "
                f"{name}"
            )

            records_processed = function()

            duration_seconds = (
                time.perf_counter() - timer_started
            )

            result = UpdateStepResult(
                name=name,
                status="SUCCESS",
                duration_seconds=duration_seconds,
                records_processed=records_processed,
                error_message=None,
            )

            print(
                f"Finished: {name} "
                f"({duration_seconds:.1f} seconds)"
            )

            break

        except DatasetNotAvailableYetError as error:
            duration_seconds = (
                time.perf_counter() - timer_started
            )

            message = str(error)

            result = UpdateStepResult(
                name=name,
                status="SKIPPED",
                duration_seconds=duration_seconds,
                records_processed=None,
                error_message=message,
            )

            print(
                f"Skipped: {name} "
                f"({duration_seconds:.1f} seconds)"
            )
            print(
                "Dataset is not published yet. "
                f"{message}"
            )

            break

        except Exception as error:
            last_error = error

            print(
                f"Attempt {attempt} failed for {name}: "
                f"{error}"
            )
            traceback.print_exc()

            if attempt < max_attempts:
                wait_seconds = (
                    retry_delay_seconds * attempt
                )

                print(
                    f"Retrying {name} in "
                    f"{wait_seconds} seconds..."
                )

                time.sleep(wait_seconds)

    if result is None:
        duration_seconds = (
            time.perf_counter() - timer_started
        )

        result = UpdateStepResult(
            name=name,
            status="FAILED",
            duration_seconds=duration_seconds,
            records_processed=None,
            error_message=(
                str(last_error)
                if last_error is not None
                else "Unknown updater error."
            ),
        )

        print(
            f"Failed permanently after "
            f"{max_attempts} attempts: {name}"
        )

    finished_at = utc_now()

    try:
        save_sync_step(
            run_id=run_id,
            result=result,
            started_at=started_at,
            finished_at=finished_at,
        )
    except Exception as logging_error:
        print(
            "Warning: the updater could not save the "
            f"'{name}' logging record: {logging_error}"
        )
        traceback.print_exc()

    return result


def build_update_steps(
    *,
    season: int,
    selection: UpdateSelection,
    weekly_batch_size: int,
    play_batch_size: int,
    verify_tls: bool,
) -> list[tuple[str, Callable[[], int | None]]]:
    """Build the ordered list of loader steps."""
    steps: list[
        tuple[str, Callable[[], int | None]]
    ] = []

    if selection.include_teams:
        steps.append(
            (
                "Teams",
                lambda: run_void_loader(
                    import_teams,
                ),
            )
        )

    if selection.include_players:
        steps.append(
            (
                "Players",
                lambda: run_void_loader(
                    import_players,
                ),
            )
        )

    if selection.include_games:
        steps.append(
            (
                "Regular-season and postseason games",
                lambda: run_void_loader(
                    import_games,
                ),
            )
        )

    if selection.include_preseason:
        steps.append(
            (
                "Preseason games",
                lambda: run_void_loader(
                    lambda: import_preseason_games(
                        [season],
                        verify_tls=verify_tls,
                    )
                ),
            )
        )

    if selection.include_weekly_stats:
        steps.append(
            (
                "Weekly player statistics",
                lambda: import_weekly_stats(
                    seasons=[season],
                    dry_run=False,
                    batch_size=weekly_batch_size,
                ),
            )
        )

    if selection.include_plays:
        steps.append(
            (
                "Play-by-play",
                lambda: run_void_loader(
                    lambda: load_plays(
                        seasons=[season],
                        batch_size=play_batch_size,
                        dry_run=False,
                    )
                ),
            )
        )

    return steps


@serialized_job
def update_platform(
    *,
    season: int,
    mode: str = "full",
    weekly_batch_size: int = DEFAULT_WEEKLY_BATCH_SIZE,
    play_batch_size: int = DEFAULT_PLAY_BATCH_SIZE,
    verify_tls: bool = True,
    continue_on_error: bool = False,
    stale_run_minutes: int = DEFAULT_STALE_RUN_MINUTES,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    retry_delay_seconds: int = DEFAULT_RETRY_DELAY_SECONDS,
) -> list[UpdateStepResult]:
    """Run one updater mode in dependency-safe order."""
    selection = get_mode_selection(mode)

    steps = build_update_steps(
        season=season,
        selection=selection,
        weekly_batch_size=weekly_batch_size,
        play_batch_size=play_batch_size,
        verify_tls=verify_tls,
    )

    if not steps:
        print("No update steps were selected.")
        return []

    check_for_active_sync_run(
        stale_after_minutes=stale_run_minutes,
        lock_acquired=True,
    )

    print()
    print("Fantasy Football Intelligence Platform Updater")
    print(f"Mode:         {mode.upper()}")
    print(f"Season:       {season}")
    print(f"Max attempts: {max_attempts}")
    print(
        "Started:      "
        f"{datetime.now().isoformat(timespec='seconds')}"
    )

    run_started_at = utc_now()

    run_id = create_sync_run(
        season=season,
        total_steps=len(steps),
    )

    print(f"Sync run ID:  {run_id}")

    results: list[UpdateStepResult] = []

    try:
        for name, function in steps:
            result = run_step(
                name=name,
                function=function,
                run_id=run_id,
                max_attempts=max_attempts,
                retry_delay_seconds=retry_delay_seconds,
            )

            results.append(result)

            if (
                not result.success
                and not continue_on_error
            ):
                print()
                print(
                    "Stopping because a required update step "
                    "failed. Use --continue-on-error to attempt "
                    "later steps."
                )
                break

    finally:
        finish_sync_run(
            run_id=run_id,
            results=results,
            started_at=run_started_at,
        )

    print_update_summary(results)

    return results


def run_void_loader(
    function: Callable[[], None],
) -> None:
    """Run a loader that does not return a record count."""
    function()
    return None


def print_update_summary(
    results: list[UpdateStepResult],
) -> None:
    """Print a readable update summary."""
    print()
    print("=" * 72)
    print("Update Summary")
    print("=" * 72)

    for result in results:
        record_text = (
            f" | records: {result.records_processed}"
            if result.records_processed is not None
            else ""
        )

        print(
            f"{result.status:<7} | "
            f"{result.name:<38} | "
            f"{result.duration_seconds:>8.1f}s"
            f"{record_text}"
        )

        if result.error_message:
            label = (
                "Skipped"
                if result.status == "SKIPPED"
                else "Error"
            )
            print(f"          {label}: {result.error_message}")

    succeeded, skipped, failed = count_step_statuses(
        results
    )

    total_duration = sum(
        result.duration_seconds
        for result in results
    )

    print("-" * 72)
    print(f"Succeeded: {succeeded}")
    print(f"Skipped:   {skipped}")
    print(f"Failed:    {failed}")
    print(f"Duration:  {total_duration:.1f} seconds")
    print(
        "Finished:  "
        f"{datetime.now().isoformat(timespec='seconds')}"
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description=(
            "Refresh NFL teams, players, games, weekly stats, "
            "and play-by-play data."
        )
    )

    parser.add_argument(
        "--mode",
        choices=VALID_MODES,
        default="full",
        help=(
            "Update mode: full, scores, stats, weekly-stats, play-by-play, or rosters. "
            "Defaults to full."
        ),
    )

    parser.add_argument(
        "--season",
        type=int,
        default=None,
        help=(
            "NFL season to update. Defaults to automatic "
            "season detection."
        ),
    )

    parser.add_argument(
        "--weekly-batch-size",
        type=int,
        default=DEFAULT_WEEKLY_BATCH_SIZE,
    )

    parser.add_argument(
        "--play-batch-size",
        type=int,
        default=DEFAULT_PLAY_BATCH_SIZE,
    )

    parser.add_argument(
        "--stale-run-minutes",
        type=int,
        default=DEFAULT_STALE_RUN_MINUTES,
        help=(
            "Legacy bookkeeping threshold. The database lock always prevents "
            "overlap; orphaned RUNNING records are recovered after acquiring it."
        ),
    )

    parser.add_argument(
        "--max-attempts",
        type=int,
        default=DEFAULT_MAX_ATTEMPTS,
        help="Maximum attempts for each loader step.",
    )

    parser.add_argument(
        "--retry-delay-seconds",
        type=int,
        default=DEFAULT_RETRY_DELAY_SECONDS,
        help=(
            "Base delay between retries. Each later retry "
            "waits progressively longer."
        ),
    )

    parser.add_argument(
        "--continue-on-error",
        action="store_true",
    )

    parser.add_argument(
        "--no-verify-tls",
        action="store_true",
        help=(
            "Disable TLS verification for preseason ESPN "
            "requests. Use only in a trusted development "
            "environment."
        ),
    )

    return parser.parse_args()


def validate_arguments(
    arguments: argparse.Namespace,
) -> None:
    """Reject invalid numeric command-line options."""
    if arguments.weekly_batch_size < 1:
        raise ValueError(
            "--weekly-batch-size must be at least 1."
        )

    if arguments.play_batch_size < 1:
        raise ValueError(
            "--play-batch-size must be at least 1."
        )

    if arguments.stale_run_minutes < 1:
        raise ValueError(
            "--stale-run-minutes must be at least 1."
        )

    if arguments.max_attempts < 1:
        raise ValueError(
            "--max-attempts must be at least 1."
        )

    if arguments.retry_delay_seconds < 0:
        raise ValueError(
            "--retry-delay-seconds cannot be negative."
        )


def main() -> int:
    """Run the updater from the command line."""
    arguments = parse_arguments()

    try:
        validate_arguments(arguments)
    except ValueError as error:
        print(f"Invalid updater arguments: {error}")
        return 2

    season = (
        arguments.season
        if arguments.season is not None
        else determine_nfl_season()
    )

    try:
        results = update_platform(
            season=season,
            mode=arguments.mode,
            weekly_batch_size=(
                arguments.weekly_batch_size
            ),
            play_batch_size=(
                arguments.play_batch_size
            ),
            verify_tls=not arguments.no_verify_tls,
            continue_on_error=(
                arguments.continue_on_error
            ),
            stale_run_minutes=(
                arguments.stale_run_minutes
            ),
            max_attempts=(
                arguments.max_attempts
            ),
            retry_delay_seconds=(
                arguments.retry_delay_seconds
            ),
        )

    except RuntimeError as error:
        print()
        print("Updater could not start:")
        print(error)
        return 1

    except Exception as error:
        print()
        print("Updater encountered an unexpected error:")
        print(error)
        traceback.print_exc()
        return 1

    if not results:
        return 0

    return (
        0
        if all(result.success for result in results)
        else 1
    )


if __name__ == "__main__":
    sys.exit(main())
