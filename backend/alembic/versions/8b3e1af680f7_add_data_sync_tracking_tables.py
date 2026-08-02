"""Add data sync tracking tables

Revision ID: 8b3e1af680f7
Revises: 832c3fe741ca
Create Date: 2026-08-02 17:23:41.170721

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b3e1af680f7'
down_revision: Union[str, Sequence[str], None] = '832c3fe741ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "data_sync_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "duration_seconds",
            sa.Float(),
            nullable=True,
        ),
        sa.Column(
            "total_steps",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "successful_steps",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "failed_steps",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_data_sync_runs_season"),
        "data_sync_runs",
        ["season"],
        unique=False,
    )

    op.create_index(
        op.f("ix_data_sync_runs_status"),
        "data_sync_runs",
        ["status"],
        unique=False,
    )

    op.create_table(
        "data_sync_steps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("step_name", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "duration_seconds",
            sa.Float(),
            nullable=True,
        ),
        sa.Column(
            "records_processed",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["data_sync_runs.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_data_sync_steps_run_id"),
        "data_sync_steps",
        ["run_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_data_sync_steps_status"),
        "data_sync_steps",
        ["status"],
        unique=False,
    )

    op.create_index(
        op.f("ix_data_sync_steps_step_name"),
        "data_sync_steps",
        ["step_name"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_data_sync_steps_step_name"),
        table_name="data_sync_steps",
    )

    op.drop_index(
        op.f("ix_data_sync_steps_status"),
        table_name="data_sync_steps",
    )

    op.drop_index(
        op.f("ix_data_sync_steps_run_id"),
        table_name="data_sync_steps",
    )

    op.drop_table("data_sync_steps")

    op.drop_index(
        op.f("ix_data_sync_runs_status"),
        table_name="data_sync_runs",
    )

    op.drop_index(
        op.f("ix_data_sync_runs_season"),
        table_name="data_sync_runs",
    )

    op.drop_table("data_sync_runs")