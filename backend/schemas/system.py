"""Pydantic schemas for platform data-sync status."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_serializer


class PublicSyncResponse(BaseModel):
    """Raw operational errors stay in database records and server logs."""

    error_message: str | None = None

    @field_serializer("error_message")
    def hide_operational_error(self, value):
        return None


class DataSyncStepResponse(PublicSyncResponse):
    """One completed step inside a data-sync run."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    step_name: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: float | None
    records_processed: int | None
    error_message: str | None


class DataSyncRunSummaryResponse(PublicSyncResponse):
    """Summary information for one complete updater run."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    season: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: float | None
    total_steps: int
    successful_steps: int
    failed_steps: int
    error_message: str | None


class DataSyncRunDetailResponse(DataSyncRunSummaryResponse):
    """One updater run with all of its loader steps."""

    steps: list[DataSyncStepResponse]


class DatasetStatusResponse(PublicSyncResponse):
    """Most recent status for one updater dataset."""

    dataset: str
    status: str
    last_started_at: datetime | None
    last_finished_at: datetime | None
    duration_seconds: float | None
    records_processed: int | None
    error_message: str | None


class SystemStatusResponse(BaseModel):
    """Current health and freshness of platform data."""

    status: str
    current_season: int
    latest_run_id: int | None
    latest_run_status: str | None
    latest_run_started_at: datetime | None
    latest_run_finished_at: datetime | None
    last_successful_update_at: datetime | None
    age_minutes: float | None
    stale_after_minutes: int
    datasets: list[DatasetStatusResponse]


class SyncHistoryResponse(BaseModel):
    """Paginated update-run history."""

    page: int
    page_size: int
    total_runs: int
    total_pages: int
    runs: list[DataSyncRunSummaryResponse]
