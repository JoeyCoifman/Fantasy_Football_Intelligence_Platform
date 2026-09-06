"""Add standalone draft session settings

Revision ID: 26a4f8d91bb7
Revises: e7a5c129aa36
Create Date: 2026-08-21 23:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "26a4f8d91bb7"
down_revision: Union[str, Sequence[str], None] = "e7a5c129aa36"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    for name, default in (
        ("qb_slots", 1),
        ("rb_slots", 2),
        ("wr_slots", 2),
        ("te_slots", 1),
        ("flex_slots", 1),
        ("superflex_slots", 0),
        ("dst_slots", 1),
        ("bench_slots", 7),
        ("ir_slots", 0),
        ("draft_pick_seconds", 90),
    ):
        op.add_column(
            "draft_sessions",
            sa.Column(
                name,
                sa.Integer(),
                nullable=False,
                server_default=str(default),
            ),
        )
        op.alter_column(
            "draft_sessions",
            name,
            server_default=None,
        )


def downgrade() -> None:
    """Downgrade schema."""
    for name in (
        "draft_pick_seconds",
        "ir_slots",
        "bench_slots",
        "dst_slots",
        "superflex_slots",
        "flex_slots",
        "te_slots",
        "wr_slots",
        "rb_slots",
        "qb_slots",
    ):
        op.drop_column("draft_sessions", name)
