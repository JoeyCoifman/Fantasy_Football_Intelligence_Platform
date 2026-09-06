"""Reusable accessors for uploaded player projection datasets."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.player_projection_2026 import (
    PlayerProjection2026,
)


PROJECTION_2026_SOURCE = "2026_upload"
PROJECTION_2026_SEASON = 2026
PROJECTION_2026_SCORING_FORMAT = "ppr"
PROJECTED_2026_POSITIONS = {
    "QB",
    "RB",
    "WR",
    "TE",
}


@dataclass(frozen=True)
class PlayerProjectionSnapshot:
    """Projection fields used by draft and AI workflows."""

    player_id: str
    season: int
    scoring_format: str
    source: str
    overall_rank: int | None
    tier: int | None
    position: str | None
    position_rank: str | None
    adp: float | None
    projected_ppg: float | None
    previous_season_ppg: float | None
    age: float | None
    adp_difference: float | None

    @property
    def projection_available(self) -> bool:
        return (
            self.projected_ppg is not None
            and self.projected_ppg > 0
        )


def is_2026_ppr_projection_context(
    *,
    season: int,
    scoring_format: str,
) -> bool:
    """Return whether the uploaded 2026 PPR projections apply."""
    return (
        int(season) == PROJECTION_2026_SEASON
        and scoring_format == PROJECTION_2026_SCORING_FORMAT
    )


def normalize_projection_position(
    position: str | None,
) -> str | None:
    normalized = (
        position or ""
    ).strip().upper()

    if normalized == "DEF":
        return "DST"

    return normalized or None


def fetch_player_projection(
    *,
    database: Session,
    player_id: str,
    season: int,
    scoring_format: str,
) -> PlayerProjectionSnapshot | None:
    """Return one uploaded projection when the context supports it."""
    projections = fetch_player_projection_map(
        database=database,
        player_ids=[player_id],
        season=season,
        scoring_format=scoring_format,
    )
    return projections.get(player_id)


def fetch_player_projection_map(
    *,
    database: Session,
    season: int,
    scoring_format: str,
    player_ids: Iterable[str] | None = None,
    positions: Iterable[str] | None = None,
    require_projected_ppg: bool = False,
) -> dict[str, PlayerProjectionSnapshot]:
    """
    Batch-load uploaded projections keyed by player ID.

    Unsupported seasons/formats intentionally return an empty map so callers
    keep using their existing historical data paths.
    """
    if not is_2026_ppr_projection_context(
        season=season,
        scoring_format=scoring_format,
    ):
        return {}

    normalized_player_ids = {
        player_id.strip()
        for player_id in (
            player_ids or []
        )
        if player_id.strip()
    }

    normalized_positions = {
        normalized_position
        for normalized_position in (
            normalize_projection_position(
                position
            )
            for position in (
                positions or []
            )
        )
        if normalized_position
    }

    filters = [
        PlayerProjection2026.season
        == PROJECTION_2026_SEASON,
        PlayerProjection2026.source
        == PROJECTION_2026_SOURCE,
        PlayerProjection2026.scoring_format
        == PROJECTION_2026_SCORING_FORMAT,
    ]

    if normalized_player_ids:
        filters.append(
            PlayerProjection2026.player_id.in_(
                normalized_player_ids
            )
        )

    if normalized_positions:
        filters.append(
            PlayerProjection2026.position.in_(
                normalized_positions
            )
        )

    if require_projected_ppg:
        filters.append(
            PlayerProjection2026.projected_ppg.is_not(
                None
            )
        )

    rows = database.scalars(
        select(PlayerProjection2026).where(
            *filters
        )
    ).all()

    return {
        row.player_id: snapshot_from_projection(
            row
        )
        for row in rows
        if row.player_id
    }


def snapshot_from_projection(
    projection: PlayerProjection2026,
) -> PlayerProjectionSnapshot:
    """Convert an ORM projection row into a plain value object."""
    return PlayerProjectionSnapshot(
        player_id=projection.player_id,
        season=projection.season,
        scoring_format=projection.scoring_format,
        source=projection.source,
        overall_rank=projection.overall_rank,
        tier=projection.tier,
        position=normalize_projection_position(
            projection.position
        ),
        position_rank=projection.position_rank,
        adp=projection.adp,
        projected_ppg=projection.projected_ppg,
        previous_season_ppg=(
            projection.previous_season_ppg
        ),
        age=projection.age,
        adp_difference=projection.adp_difference,
    )
