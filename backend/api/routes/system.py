"""FastAPI routes for platform data-sync status."""

from __future__ import annotations

from math import ceil
from secrets import compare_digest

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.database import SessionLocal
from app.config import settings
from Data_Pipeline.updater import determine_nfl_season
from models.data_sync_run import DataSyncRun, DataSyncStep
from schemas.system import (
    DatasetStatusResponse,
    DataSyncRunDetailResponse,
    DataSyncRunSummaryResponse,
    SyncHistoryResponse,
    SystemStatusResponse,
)


def require_operations_access(x_operations_token: str | None = Header(default=None)) -> None:
    """Diagnostics are disabled unless a separate server-only secret is configured."""
    expected = settings.SYSTEM_STATUS_TOKEN
    if not expected:
        raise HTTPException(status_code=404, detail="Not found.")
    if not x_operations_token or not compare_digest(x_operations_token.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="Forbidden.")


router = APIRouter(
    prefix="/system",
    tags=["System"],
    dependencies=[Depends(require_operations_access)],
    include_in_schema=False,
)

DEFAULT_STALE_AFTER_MINUTES = 24 * 60


@router.get(
    "/status",
    response_model=SystemStatusResponse,
)
def get_system_status(
    stale_after_minutes: int = Query(
        default=DEFAULT_STALE_AFTER_MINUTES,
        ge=1,
        le=10080,
    ),
) -> SystemStatusResponse:
    """Return current platform data health and freshness."""
    database = SessionLocal()

    try:
        latest_run = database.scalar(
            select(DataSyncRun)
            .order_by(DataSyncRun.started_at.desc())
            .limit(1)
        )

        latest_successful_run = database.scalar(
            select(DataSyncRun)
            .where(DataSyncRun.status == "SUCCESS")
            .order_by(DataSyncRun.finished_at.desc())
            .limit(1)
        )

        latest_steps_subquery = (
            select(
                DataSyncStep.step_name.label("step_name"),
                func.max(DataSyncStep.id).label("latest_step_id"),
            )
            .group_by(DataSyncStep.step_name)
            .subquery()
        )

        latest_steps = list(
            database.scalars(
                select(DataSyncStep)
                .join(
                    latest_steps_subquery,
                    DataSyncStep.id
                    == latest_steps_subquery.c.latest_step_id,
                )
                .order_by(DataSyncStep.step_name)
            ).all()
        )

        datasets = [
            DatasetStatusResponse(
                dataset=step.step_name,
                status=step.status,
                last_started_at=step.started_at,
                last_finished_at=step.finished_at,
                duration_seconds=step.duration_seconds,
                records_processed=step.records_processed,
                error_message=step.error_message,
            )
            for step in latest_steps
        ]

        last_successful_update_at = (
            latest_successful_run.finished_at
            if latest_successful_run is not None
            else None
        )

        age_minutes: float | None = None

        if last_successful_update_at is not None:
            from datetime import datetime, timezone

            current_time = datetime.now(timezone.utc)

            age_minutes = round(
                (
                    current_time
                    - last_successful_update_at
                ).total_seconds()
                / 60,
                2,
            )

        if latest_run is None:
            health_status = "NEVER_UPDATED"
        elif latest_run.status == "RUNNING":
            health_status = "UPDATING"
        elif latest_run.status in {"FAILED", "PARTIAL"}:
            health_status = "FAILED"
        elif (
            age_minutes is not None
            and age_minutes > stale_after_minutes
        ):
            health_status = "STALE"
        else:
            health_status = "HEALTHY"

        return SystemStatusResponse(
            status=health_status,
            current_season=determine_nfl_season(),
            latest_run_id=(
                latest_run.id
                if latest_run is not None
                else None
            ),
            latest_run_status=(
                latest_run.status
                if latest_run is not None
                else None
            ),
            latest_run_started_at=(
                latest_run.started_at
                if latest_run is not None
                else None
            ),
            latest_run_finished_at=(
                latest_run.finished_at
                if latest_run is not None
                else None
            ),
            last_successful_update_at=last_successful_update_at,
            age_minutes=age_minutes,
            stale_after_minutes=stale_after_minutes,
            datasets=datasets,
        )
    finally:
        database.close()


@router.get(
    "/history",
    response_model=SyncHistoryResponse,
)
def get_sync_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> SyncHistoryResponse:
    """Return paginated data-sync run history."""
    database = SessionLocal()

    try:
        total_runs = (
            database.scalar(
                select(func.count())
                .select_from(DataSyncRun)
            )
            or 0
        )

        total_pages = (
            ceil(total_runs / page_size)
            if total_runs
            else 0
        )

        offset = (page - 1) * page_size

        runs = list(
            database.scalars(
                select(DataSyncRun)
                .order_by(DataSyncRun.started_at.desc())
                .offset(offset)
                .limit(page_size)
            ).all()
        )

        return SyncHistoryResponse(
            page=page,
            page_size=page_size,
            total_runs=total_runs,
            total_pages=total_pages,
            runs=[
                DataSyncRunSummaryResponse.model_validate(run)
                for run in runs
            ],
        )
    finally:
        database.close()


@router.get(
    "/runs/{run_id}",
    response_model=DataSyncRunDetailResponse,
)
def get_sync_run(
    run_id: int,
) -> DataSyncRunDetailResponse:
    """Return one data-sync run and all of its steps."""
    database = SessionLocal()

    try:
        sync_run = database.scalar(
            select(DataSyncRun)
            .options(
                selectinload(DataSyncRun.steps)
            )
            .where(DataSyncRun.id == run_id)
        )

        if sync_run is None:
            raise HTTPException(
                status_code=404,
                detail="Data sync run not found.",
            )

        sync_run.steps.sort(
            key=lambda step: step.started_at
        )

        return DataSyncRunDetailResponse.model_validate(
            sync_run
        )
    finally:
        database.close()
