"""Add profile and team branding fields

Revision ID: b8d4a91f47c2
Revises: 56ec3e7b0706
Create Date: 2026-08-20 22:15:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d4a91f47c2"
down_revision: Union[str, Sequence[str], None] = "56ec3e7b0706"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("avatar_url", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("favorite_nfl_team", sa.String(length=5), nullable=True),
    )
    op.add_column(
        "fantasy_teams",
        sa.Column("favorite_nfl_team", sa.String(length=5), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("fantasy_teams", "favorite_nfl_team")
    op.drop_column("users", "favorite_nfl_team")
    op.drop_column("users", "avatar_url")
