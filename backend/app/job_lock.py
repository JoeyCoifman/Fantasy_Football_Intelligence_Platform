"""Cross-process serialization for scheduled database writers."""

from contextlib import contextmanager
from functools import wraps

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from app.config import settings


JOB_LOCK_KEY = 4815162342


class JobAlreadyRunning(RuntimeError):
    """Another scheduled writer owns the database lock."""


@contextmanager
def scheduled_job_lock():
    """Hold a session lock across loader commits; never expire a live owner."""
    url = make_url(settings.DATABASE_URL)
    if url.get_backend_name() != "postgresql" or url.port == 6543:
        raise RuntimeError("Scheduled jobs require a PostgreSQL direct or session-mode DATABASE_URL, not transaction pooling.")
    # A dedicated physical connection is required for session-level advisory locks.
    lock_engine = create_engine(url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    try:
        with lock_engine.connect() as connection:
            acquired = connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": JOB_LOCK_KEY})
            if not acquired:
                raise JobAlreadyRunning("Another scheduled update is active; skipping this execution.")
            try:
                yield
            finally:
                connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": JOB_LOCK_KEY})
    finally:
        lock_engine.dispose()


def serialized_job(function):
    """Skip overlapping cron invocations successfully instead of queueing copies."""
    @wraps(function)
    def run(*args, **kwargs):
        try:
            with scheduled_job_lock():
                return function(*args, **kwargs)
        except JobAlreadyRunning as exc:
            print(str(exc), flush=True)
            return []
    return run
