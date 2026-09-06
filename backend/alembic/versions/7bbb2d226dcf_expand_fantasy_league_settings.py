"""Expand fantasy league settings

Revision ID: 7bbb2d226dcf
Revises: 91d7e5a3c642
Create Date: 2026-08-07 15:16:12.585177
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7bbb2d226dcf"
down_revision: Union[str, Sequence[str], None] = "91d7e5a3c642"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # ---------------------------------------------------------
    # SCORING SETTINGS
    # ---------------------------------------------------------

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "reception_points",
            sa.Float(),
            nullable=False,
            server_default="1.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "passing_yards_per_point",
            sa.Float(),
            nullable=False,
            server_default="25.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "passing_td_points",
            sa.Float(),
            nullable=False,
            server_default="4.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "interception_points",
            sa.Float(),
            nullable=False,
            server_default="-2.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "rushing_yards_per_point",
            sa.Float(),
            nullable=False,
            server_default="10.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "rushing_td_points",
            sa.Float(),
            nullable=False,
            server_default="6.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "receiving_yards_per_point",
            sa.Float(),
            nullable=False,
            server_default="10.0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "receiving_td_points",
            sa.Float(),
            nullable=False,
            server_default="6.0",
        ),
    )

    # ---------------------------------------------------------
    # ROSTER SETTINGS
    # ---------------------------------------------------------

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "qb_slots",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "rb_slots",
            sa.Integer(),
            nullable=False,
            server_default="2",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "wr_slots",
            sa.Integer(),
            nullable=False,
            server_default="2",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "te_slots",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "flex_slots",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "superflex_slots",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "dst_slots",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "bench_slots",
            sa.Integer(),
            nullable=False,
            server_default="7",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "ir_slots",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    # ---------------------------------------------------------
    # DRAFT SETTINGS
    # ---------------------------------------------------------

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "draft_type",
            sa.String(length=30),
            nullable=False,
            server_default="snake",
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "draft_rounds",
            sa.Integer(),
            nullable=False,
            server_default="15",
        ),
    )

    # ---------------------------------------------------------
    # WAIVER SETTINGS
    # ---------------------------------------------------------

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "use_faab",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "faab_budget",
            sa.Integer(),
            nullable=True,
        ),
    )

    # ---------------------------------------------------------
    # PLAYOFF SETTINGS
    # ---------------------------------------------------------

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "playoff_team_count",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "fantasy_leagues",
        sa.Column(
            "playoff_start_week",
            sa.Integer(),
            nullable=True,
        ),
    )

    # ---------------------------------------------------------
    # EXISTING LEAGUE DATA
    # ---------------------------------------------------------

    # Existing leagues may have NULL team_count values.
    # Populate them before making the column non-nullable.
    op.execute(
        """
        UPDATE fantasy_leagues
        SET team_count = 12
        WHERE team_count IS NULL
        """
    )

    op.alter_column(
        "fantasy_leagues",
        "team_count",
        existing_type=sa.INTEGER(),
        nullable=False,
    )

    # ---------------------------------------------------------
    # REMOVE TEMPORARY DATABASE DEFAULTS
    # ---------------------------------------------------------
    #
    # The server defaults above are used to safely populate existing
    # league rows during the migration.
    #
    # New league defaults are handled by the SQLAlchemy model.

    columns_with_temp_defaults = [
        "reception_points",
        "passing_yards_per_point",
        "passing_td_points",
        "interception_points",
        "rushing_yards_per_point",
        "rushing_td_points",
        "receiving_yards_per_point",
        "receiving_td_points",
        "qb_slots",
        "rb_slots",
        "wr_slots",
        "te_slots",
        "flex_slots",
        "superflex_slots",
        "dst_slots",
        "bench_slots",
        "ir_slots",
        "draft_type",
        "draft_rounds",
        "use_faab",
    ]

    for column_name in columns_with_temp_defaults:
        op.alter_column(
            "fantasy_leagues",
            column_name,
            server_default=None,
        )


def downgrade() -> None:
    """Downgrade schema."""

    op.alter_column(
        "fantasy_leagues",
        "team_count",
        existing_type=sa.INTEGER(),
        nullable=True,
    )

    op.drop_column(
        "fantasy_leagues",
        "playoff_start_week",
    )

    op.drop_column(
        "fantasy_leagues",
        "playoff_team_count",
    )

    op.drop_column(
        "fantasy_leagues",
        "faab_budget",
    )

    op.drop_column(
        "fantasy_leagues",
        "use_faab",
    )

    op.drop_column(
        "fantasy_leagues",
        "draft_rounds",
    )

    op.drop_column(
        "fantasy_leagues",
        "draft_type",
    )

    op.drop_column(
        "fantasy_leagues",
        "ir_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "bench_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "dst_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "superflex_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "flex_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "te_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "wr_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "rb_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "qb_slots",
    )

    op.drop_column(
        "fantasy_leagues",
        "receiving_td_points",
    )

    op.drop_column(
        "fantasy_leagues",
        "receiving_yards_per_point",
    )

    op.drop_column(
        "fantasy_leagues",
        "rushing_td_points",
    )

    op.drop_column(
        "fantasy_leagues",
        "rushing_yards_per_point",
    )

    op.drop_column(
        "fantasy_leagues",
        "interception_points",
    )

    op.drop_column(
        "fantasy_leagues",
        "passing_td_points",
    )

    op.drop_column(
        "fantasy_leagues",
        "passing_yards_per_point",
    )

    op.drop_column(
        "fantasy_leagues",
        "reception_points",
    )