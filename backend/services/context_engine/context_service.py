"""Public Fantasy IQ Context Engine service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.routes.analytics_helpers import (
    ScoringFormat,
)
from models.player import Player
from models.weekly_fantasy_stat import (
    WeeklyFantasyStat,
)
from schemas.context_engine import (
    PlayerContextResponse,
)
from services.context_engine.bye_week import (
    determine_bye_week,
)
from services.context_engine.defensive_matchup import (
    build_defensive_matchup_context,
)
from services.context_engine.matchup import (
    build_game_context,
    get_team_game,
)
from services.context_engine.usage_trends import (
    build_usage_context,
)
from services.context_engine.venue import (
    build_venue_context,
)
from services.context_engine.weather import (
    build_weather_context,
)


class ContextService:
    """Primary interface for Fantasy IQ contextual analytics."""

    def __init__(
        self,
        database: Session,
    ) -> None:
        self.database = database

    def resolve_player_team(
        self,
        *,
        player: Player,
        season: int,
        week: int,
    ) -> str | None:
        """
        Resolve team using season data first and Player.latest_team second.

        This avoids relying entirely on current-team metadata for historical
        contexts.
        """

        team = self.database.scalar(
            select(
                WeeklyFantasyStat.team
            )
            .where(
                WeeklyFantasyStat.player_id
                == player.gsis_id,
                WeeklyFantasyStat.season
                == season,
                WeeklyFantasyStat.week
                <= week,
                WeeklyFantasyStat.team
                .is_not(None),
            )
            .order_by(
                WeeklyFantasyStat.week.desc()
            )
            .limit(1)
        )

        return (
            team
            or player.latest_team
        )

    def get_player_context(
        self,
        *,
        player_id: str,
        season: int,
        week: int,
        scoring_format: ScoringFormat = "ppr",
    ) -> PlayerContextResponse:
        """Build unified player context."""

        player = self.database.get(
            Player,
            player_id,
        )

        if player is None:
            raise ValueError(
                f"Player {player_id} was not found."
            )

        team = self.resolve_player_team(
            player=player,
            season=season,
            week=week,
        )

        is_bye = determine_bye_week(
            database=self.database,
            team=team,
            season=season,
            week=week,
        )

        game = (
            get_team_game(
                database=self.database,
                team=team,
                season=season,
                week=week,
            )
            if team
            else None
        )

        game_context = build_game_context(
            game=game,
            team=team,
            season=season,
            week=week,
            is_bye_week=is_bye,
        )

        venue_context = (
            build_venue_context(
                game
            )
        )

        weather_context = (
            build_weather_context(
                game
            )
        )

        usage_context = (
            build_usage_context(
                database=self.database,
                player_id=player_id,
                season=season,
                week=week,
                scoring_format=scoring_format,
            )
        )

        opponent = (
            game_context.get(
                "opponent"
            )
        )

        defensive_context = (
            build_defensive_matchup_context(
                database=self.database,
                opponent=opponent,
                position=player.position,
                season=season,
                week=week,
                scoring_format=scoring_format,
            )
        )

        warnings: list[str] = []

        if is_bye is True:
            warnings.append(
                "Player's team appears to be on bye this week."
            )

        if game is None and is_bye is None:
            warnings.append(
                "No reliable schedule information is available for this week."
            )

        if (
            weather_context[
                "availability"
            ]
            == "unavailable"
        ):
            warnings.append(
                "Stored game weather is unavailable."
            )

        availability_values = [
            venue_context[
                "availability"
            ],
            weather_context[
                "availability"
            ],
            usage_context[
                "availability"
            ],
            defensive_context[
                "availability"
            ],
        ]

        available_count = sum(
            value == "available"
            for value
            in availability_values
        )

        if available_count >= 3:
            overall_availability = (
                "available"
            )

        elif available_count > 0:
            overall_availability = (
                "partial"
            )

        else:
            overall_availability = (
                "unavailable"
            )

        return PlayerContextResponse(
            player_id=player.gsis_id,
            display_name=(
                player.display_name
            ),
            position=player.position,
            team=team,
            season=season,
            week=week,
            scoring_format=(
                scoring_format
            ),
            game=game_context,
            venue=venue_context,
            weather=weather_context,
            usage=usage_context,
            defensive_matchup=(
                defensive_context
            ),
            context_availability=(
                overall_availability
            ),
            warnings=warnings,
        )