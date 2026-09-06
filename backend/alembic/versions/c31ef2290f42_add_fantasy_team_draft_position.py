"""Add fantasy team draft position

Revision ID: c31ef2290f42
Revises: b8d4a91f47c2
Create Date: 2026-08-20 23:05:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c31ef2290f42"
down_revision: Union[str, Sequence[str], None] = "b8d4a91f47c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "fantasy_teams",
        sa.Column("draft_position", sa.Integer(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_fantasy_team_league_draft_position",
        "fantasy_teams",
        ["league_id", "draft_position"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "uq_fantasy_team_league_draft_position",
        "fantasy_teams",
        type_="unique",
    )
    op.drop_column("fantasy_teams", "draft_position")
