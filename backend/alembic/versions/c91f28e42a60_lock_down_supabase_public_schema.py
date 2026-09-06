"""Lock down direct Supabase access to the public schema.

Revision ID: c91f28e42a60
Revises: 8af38c91d842
Create Date: 2026-09-01
"""

from typing import Sequence, Union

from alembic import op


revision: str = "c91f28e42a60"
down_revision: Union[str, Sequence[str], None] = "8af38c91d842"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM anon, authenticated")
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated")
    op.execute("REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public FROM anon, authenticated")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE ALL PRIVILEGES ON TABLES FROM anon, authenticated"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE ALL PRIVILEGES ON SEQUENCES FROM anon, authenticated"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE ALL PRIVILEGES ON FUNCTIONS FROM anon, authenticated"
    )
    op.execute(
        """
        DO $$
        DECLARE table_row record;
        BEGIN
            FOR table_row IN
                SELECT tablename FROM pg_tables WHERE schemaname = 'public'
            LOOP
                EXECUTE format(
                    'ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',
                    table_row.tablename
                );
            END LOOP;
        END $$
        """
    )


def downgrade() -> None:
    # A downgrade deliberately keeps access revoked. Restoring blanket grants
    # would recreate the vulnerability this migration closes.
    pass
