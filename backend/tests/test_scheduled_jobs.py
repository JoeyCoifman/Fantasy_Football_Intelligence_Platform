"""Scheduling locks and public operational-data redaction."""

import os
from unittest.mock import MagicMock

import pytest

from app import job_lock
from schemas.system import DataSyncRunDetailResponse, DataSyncStepResponse, DatasetStatusResponse


def mock_engine(monkeypatch, acquired=True):
    monkeypatch.setattr(job_lock.settings, "DATABASE_URL", "postgresql://test:test@localhost:5432/test")
    engine = MagicMock()
    connection = engine.connect.return_value.__enter__.return_value
    connection.scalar.return_value = acquired
    monkeypatch.setattr(job_lock, "create_engine", lambda *a, **kw: engine)
    return engine, connection


def test_lock_released_after_job_failure(monkeypatch):
    engine, connection = mock_engine(monkeypatch)
    with pytest.raises(ValueError):
        with job_lock.scheduled_job_lock():
            raise ValueError("job failed")
    assert "pg_advisory_unlock" in str(connection.execute.call_args.args[0])
    engine.dispose.assert_called_once()


def test_busy_job_does_not_run_or_unlock_owner(monkeypatch):
    engine, connection = mock_engine(monkeypatch, acquired=False)
    called = []

    @job_lock.serialized_job
    def job():
        called.append(True)

    assert job() == []
    assert not called
    connection.execute.assert_not_called()
    engine.dispose.assert_called_once()


def test_job_result_returned(monkeypatch):
    mock_engine(monkeypatch)
    assert job_lock.serialized_job(lambda: ["SUCCESS"])() == ["SUCCESS"]


def test_transaction_pooler_rejected(monkeypatch):
    monkeypatch.setattr(job_lock.settings, "DATABASE_URL", "postgresql://test:test@localhost:6543/test")
    with pytest.raises(RuntimeError, match="session-mode"):
        with job_lock.scheduled_job_lock():
            pytest.fail("Must not start on transaction pooling")


def test_all_job_entrypoints_share_lock():
    from Data_Pipeline.updater import update_platform
    from scripts.run_league_jobs import run_jobs
    assert hasattr(update_platform, "__wrapped__")
    assert hasattr(run_jobs, "__wrapped__")


@pytest.mark.parametrize("mode,expected", [
    ("scores", ["import_games", "import_preseason_games"]),
    ("stats", ["import_weekly_stats", "load_plays"]),
    ("weekly-stats", ["import_weekly_stats"]),
    ("play-by-play", ["load_plays"]),
    ("rosters", ["import_teams", "import_players"]),
    ("full", ["import_teams", "import_players", "import_games", "import_preseason_games", "import_weekly_stats", "load_plays"]),
])
def test_modes_preserve_loader_order_without_production_writes(monkeypatch, mode, expected):
    from Data_Pipeline import updater
    mock_engine(monkeypatch)
    called = []
    for name in ["import_teams", "import_players", "import_games", "import_preseason_games", "import_weekly_stats", "load_plays"]:
        monkeypatch.setattr(updater, name, lambda *a, _name=name, **kw: called.append(_name))
    for name in ["check_for_active_sync_run", "save_sync_step", "finish_sync_run"]:
        monkeypatch.setattr(updater, name, lambda **kw: None)
    monkeypatch.setattr(updater, "create_sync_run", lambda **kw: 1)
    results = updater.update_platform(season=2026, mode=mode)
    assert called == expected
    assert all(result.success for result in results)


def test_raw_errors_are_redacted_in_nested_api_serialization():
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    secret = "private SQL, credentials, or filesystem paths"
    step = DataSyncStepResponse(id=1, run_id=1, step_name="Games", status="FAILED",
                               started_at=now, finished_at=now, duration_seconds=1,
                               records_processed=None, error_message=secret)
    run = DataSyncRunDetailResponse(id=1, season=2026, status="FAILED", started_at=now,
                                   finished_at=now, duration_seconds=1, total_steps=1,
                                   successful_steps=0, failed_steps=1, error_message=secret, steps=[step])
    dataset = DatasetStatusResponse(dataset="Games", status="FAILED", last_started_at=now,
                                    last_finished_at=now, duration_seconds=1,
                                    records_processed=None, error_message=secret)
    assert secret not in run.model_dump_json()
    assert run.model_dump()["steps"][0]["error_message"] is None
    assert dataset.model_dump()["error_message"] is None
    assert run.error_message == secret


@pytest.mark.skipif(not os.environ.get("TEST_JOB_DATABASE_URL"), reason="Requires isolated PostgreSQL")
def test_postgres_independent_sessions_cannot_overlap(monkeypatch):
    monkeypatch.setattr(job_lock.settings, "DATABASE_URL", os.environ["TEST_JOB_DATABASE_URL"])
    with job_lock.scheduled_job_lock():
        with pytest.raises(job_lock.JobAlreadyRunning):
            with job_lock.scheduled_job_lock():
                pytest.fail("Second session acquired a held lock")
    with job_lock.scheduled_job_lock():
        pass
