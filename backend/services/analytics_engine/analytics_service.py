"""Public service interface for Fantasy IQ analytics."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from api.routes.analytics_helpers import ScoringFormat
from services.analytics_engine.league_config import (
    LeagueAnalyticsConfig,
    build_starter_requirements,
    calculate_replacement_ranks,
    get_league_analytics_config,
)
from services.analytics_engine.league_metrics import (
    build_league_metrics,
)
from services.analytics_engine.player_metrics import (
    build_player_value_metrics,
)
from services.analytics_engine.positional_analysis import (
    PositionalPlayerValue,
    build_2026_hybrid_player_values,
    build_replacement_levels,
    fetch_positional_player_values,
)
from services.player_projection_service import (
    is_2026_ppr_projection_context,
)
from services.analytics_engine.team_metrics import (
    build_team_metrics,
)


class AnalyticsService:
    """
    Public entry point for reusable Fantasy IQ analytics.

    Feature modules should prefer this service over directly importing
    lower-level analytics functions.
    """

    def __init__(
        self,
        database: Session,
    ) -> None:
        self.database = database

    # ------------------------------------------------------------------
    # LEAGUE CONFIGURATION
    # ------------------------------------------------------------------

    def get_league_config(
        self,
        *,
        league_id: int,
    ) -> LeagueAnalyticsConfig:
        """Return normalized analytics configuration for one fantasy league."""
        return get_league_analytics_config(
            database=self.database,
            league_id=league_id,
        )

    def get_starter_requirements(
        self,
        *,
        league_id: int,
    ) -> dict[str, int]:
        """Return league-specific direct positional starter requirements."""
        league_config = self.get_league_config(
            league_id=league_id,
        )

        return build_starter_requirements(
            league_config,
        )

    def get_replacement_ranks(
        self,
        *,
        league_id: int,
    ) -> dict[str, int]:
        """Return league-specific positional replacement cutoffs."""
        league_config = self.get_league_config(
            league_id=league_id,
        )

        return calculate_replacement_ranks(
            league_config,
        )

    # ------------------------------------------------------------------
    # POSITIONAL ANALYTICS
    # ------------------------------------------------------------------

    def get_replacement_levels(
        self,
        *,
        season: int,
        season_type: str | None = "REG",
        scoring_format: ScoringFormat = "ppr",
        league_id: int | None = None,
    ) -> dict[str, float]:
        """
        Return positional replacement levels.

        When league_id is supplied, replacement cutoffs are derived from
        the league's team count and roster settings.

        When league_id is omitted, the Analytics Engine falls back to its
        legacy default replacement ranks for backwards compatibility.
        """
        league_config: LeagueAnalyticsConfig | None = None

        if league_id is not None:
            league_config = self.get_league_config(
                league_id=league_id,
            )

        return build_replacement_levels(
            database=self.database,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
            league_config=league_config,
        )

    def get_positional_player_values(
        self,
        *,
        season: int,
        season_type: str | None = "REG",
        scoring_format: ScoringFormat = "ppr",
    ) -> list[PositionalPlayerValue]:
        """Return aggregated player values used by positional analytics."""
        if is_2026_ppr_projection_context(
            season=season,
            scoring_format=scoring_format,
        ):
            return build_2026_hybrid_player_values(
                database=self.database,
                scoring_format=scoring_format,
                season_type=season_type,
            )

        return fetch_positional_player_values(
            database=self.database,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )

    # ------------------------------------------------------------------
    # PLAYER ANALYTICS
    # ------------------------------------------------------------------

    def get_player_value_metrics(
        self,
        *,
        fantasy_points_per_game: float,
        replacement_level: float,
        games_played: int,
        position: str | None,
        attempts: int = 0,
        carries: int = 0,
        targets: int = 0,
        field_goals_made: int = 0,
        field_goals_attempted: int = 0,
        extra_points_made: int = 0,
        extra_points_attempted: int = 0,
        field_goals_made_40_49: int = 0,
        field_goals_made_50_59: int = 0,
        field_goals_made_60_plus: int = 0,
    ) -> dict[str, float]:
        """Return reusable player-value metrics."""
        return build_player_value_metrics(
            fantasy_points_per_game=(
                fantasy_points_per_game
            ),
            replacement_level=(
                replacement_level
            ),
            games_played=games_played,
            position=position,
            attempts=attempts,
            carries=carries,
            targets=targets,
            field_goals_made=(
                field_goals_made
            ),
            field_goals_attempted=(
                field_goals_attempted
            ),
            extra_points_made=(
                extra_points_made
            ),
            extra_points_attempted=(
                extra_points_attempted
            ),
            field_goals_made_40_49=(
                field_goals_made_40_49
            ),
            field_goals_made_50_59=(
                field_goals_made_50_59
            ),
            field_goals_made_60_plus=(
                field_goals_made_60_plus
            ),
        )

    # ------------------------------------------------------------------
    # TEAM ANALYTICS
    # ------------------------------------------------------------------

    def get_team_metrics(
        self,
        *,
        team_id: int,
        season: int,
        season_type: str | None = "REG",
        scoring_format: ScoringFormat = "ppr",
    ) -> dict[str, Any]:
        """
        Return complete league-aware analytics for one fantasy team.

        Team analytics automatically load the fantasy team's league and
        use that league's roster and replacement settings.
        """
        return build_team_metrics(
            database=self.database,
            team_id=team_id,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )

    # ------------------------------------------------------------------
    # LEAGUE ANALYTICS
    # ------------------------------------------------------------------

    def get_league_metrics(
        self,
        *,
        league_id: int,
        season: int | None = None,
        season_type: str | None = "REG",
        scoring_format: ScoringFormat | None = None,
    ) -> dict[str, Any]:
        """Return complete analytics for one fantasy league."""
        return build_league_metrics(
            database=self.database,
            league_id=league_id,
            season=season,
            season_type=season_type,
            scoring_format=scoring_format,
        )
