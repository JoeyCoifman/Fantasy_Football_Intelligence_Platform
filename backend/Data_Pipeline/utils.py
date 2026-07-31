"""Shared utilities for NFLverse ETL operations."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal


def clean_value(value: Any) -> Any:
    """Convert incoming null-compatible values into regular Python values."""
    return None if value is None else value


def chunk_records(
    records: list[dict[str, Any]],
    chunk_size: int = 1000,
) -> Iterable[list[dict[str, Any]]]:
    """Split a large collection of records into smaller database batches."""
    for start in range(0, len(records), chunk_size):
        yield records[start : start + chunk_size]


def bulk_upsert(
    *,
    model,
    records: list[dict[str, Any]],
    conflict_columns: list,
    update_column_names: list[str],
    chunk_size: int = 1000,
) -> int:
    """Insert or update records in PostgreSQL in manageable batches."""
    if not records:
        return 0

    database: Session = SessionLocal()
    imported_count = 0

    try:
        for batch in chunk_records(records, chunk_size):
            statement = insert(model).values(batch)

            update_values = {
                column_name: getattr(statement.excluded, column_name)
                for column_name in update_column_names
            }

            statement = statement.on_conflict_do_update(
                index_elements=conflict_columns,
                set_=update_values,
            )

            database.execute(statement)
            imported_count += len(batch)

        database.commit()
        return imported_count

    except SQLAlchemyError:
        database.rollback()
        raise

    finally:
        database.close()