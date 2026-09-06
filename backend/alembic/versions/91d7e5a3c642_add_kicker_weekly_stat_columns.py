"""Add kicker weekly stat columns

Revision ID: 91d7e5a3c642
Revises: 4b5a7f93d2c1
Create Date: 2026-08-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "91d7e5a3c642"
down_revision: Union[str, Sequence[str], None] = "4b5a7f93d2c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


KICKER_COLUMNS = (
    "kicking_fg_made",
    "kicking_fg_attempts",
    "kicking_fg_missed",
    "kicking_fg_made_0_19",
    "kicking_fg_made_20_29",
    "kicking_fg_made_30_39",
    "kicking_fg_made_40_49",
    "kicking_fg_made_50_59",
    "kicking_fg_made_60_plus",
    "kicking_xp_made",
    "kicking_xp_attempts",
    "kicking_xp_missed",
)


def upgrade() -> None:
    """Upgrade schema."""
    for column_name in KICKER_COLUMNS:
        op.add_column(
            "weekly_fantasy_stats",
            sa.Column(column_name, sa.Integer(), nullable=True),
        )


def downgrade() -> None:
    """Downgrade schema."""
    for column_name in reversed(KICKER_COLUMNS):
        op.drop_column("weekly_fantasy_stats", column_name)
