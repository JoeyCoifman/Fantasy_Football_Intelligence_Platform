"""Shared utilities for NFLverse database imports."""

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.database import SessionLocal


def get_database_session() -> Generator[Session, None, None]:
    """Provide a database session and always close it afterward."""
    database = SessionLocal()

    try:
        yield database
    finally:
        database.close()