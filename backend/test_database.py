"""Test the SQLAlchemy connection to Supabase PostgreSQL."""

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import engine


def test_connection() -> None:
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database(), current_user, version();")
            )
            row = result.one()

            print("Database connection successful.")
            print(f"Database: {row[0]}")
            print(f"User: {row[1]}")
            print(f"PostgreSQL version: {row[2]}")

    except SQLAlchemyError as error:
        print("Database connection failed.")
        print(error)
        raise


if __name__ == "__main__":
    test_connection()