"""Core simulation engine for the Fantasy IQ Draft Simulator."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from models.draft_simulation import DraftSimulation
from models.draft_simulation_pick import DraftSimulationPick
from models.fantasy_league import FantasyLeague
from models.player import Player
from models.team import Team
from schemas.draft_assistant import PositionNeed
from schemas.draft_simulator import (
    DraftSimulationAdvanceResponse,
    DraftSimulationCPUDecision,
    DraftSimulationCreate,
    DraftSimulationCreateResponse,
    DraftSimulationLeagueContext,
    DraftSimulationPickResponse,
    DraftSimulationProgress,
    DraftSimulationRecommendationResponse,
    DraftSimulationStateResponse,
    DraftSimulationSummary,
    DraftSimulationTeamRosterPlayer,
    DraftSimulationTeamState,
    DraftSimulationTurnState,
    DraftSimulationUserPickResponse,
)

from services.analytics_engine import (
    AnalyticsService,
    build_starter_requirements,
    build_starter_slots,
)
from services.analytics_engine.constants import (
    POSITION_PRIORITY_WEIGHTS,
    SUPPORTED_FANTASY_POSITIONS,
)
from services.analytics_engine.team_metrics import (
    calculate_team_position_needs,
)
from services.bye_weeks import (
    build_team_bye_weeks,
)
from services.draft_assistant import (
    SINGLE_ROSTER_SPECIALIST_POSITIONS,
    build_draft_board_player,
    build_draft_recommendation_response,
    calculate_positional_scarcity_bonuses,
    fetch_draft_candidates,
    filter_draft_candidates_for_roster_limits,
)


# ============================================================================
# CONSTANTS
# ============================================================================

CPU_RANDOM_VARIATION = 4.0

CPU_CANDIDATE_POOL_SIZE = 12

MAX_CPU_PICKS_PER_ADVANCE = 500

SUPPORTED_SIMULATION_POSITIONS = tuple(
    SUPPORTED_FANTASY_POSITIONS
)


OpponentStyle = Literal[
    "balanced",
    "best_player",
    "rb_heavy",
    "wr_heavy",
    "early_qb",
    "late_qb",
    "zero_rb",
]


OPPONENT_STYLES: tuple[OpponentStyle, ...] = (
    "balanced",
    "best_player",
    "rb_heavy",
    "wr_heavy",
    "early_qb",
    "late_qb",
    "zero_rb",
)


# ============================================================================
# INTERNAL DATA TYPES
# ============================================================================


@dataclass(frozen=True)
class SimulationTurn:
    """Internal representation of one draft turn."""

    round: int
    pick_in_round: int
    overall_pick: int
    fantasy_team_number: int
    direction: Literal[
        "forward",
        "reverse",
    ]


@dataclass(frozen=True)
class SimulationRosterContext:
    """Roster information for one simulated team."""

    fantasy_team_number: int

    roster_counts: dict[str, int]

    starter_counts: dict[str, int]

    open_starter_slots: list[str]

    position_needs: list[PositionNeed]


# ============================================================================
# BASIC HELPERS
# ============================================================================


def normalize_position(
    position: str | None,
) -> str:
    """Normalize fantasy-football positions."""

    normalized = (
        position or ""
    ).strip().upper()

    if normalized == "DEF":
        return "DST"

    return normalized


def zero_position_counts() -> dict[str, int]:
    """Return zero-filled positional roster counts."""

    return {
        position: 0
        for position
        in SUPPORTED_SIMULATION_POSITIONS
    }


def clamp(
    value: float,
    minimum: float,
    maximum: float,
) -> float:
    """Clamp a numeric value."""

    return max(
        minimum,
        min(
            value,
            maximum,
        ),
    )


# ============================================================================
# SNAKE DRAFT ORDER
# ============================================================================


def calculate_team_for_pick(
    *,
    team_count: int,
    round_number: int,
    pick_in_round: int,
    draft_type: str,
) -> int:
    """
    Return the fantasy-team number assigned to a pick.

    Supports snake and linear drafts.
    """

    safe_team_count = max(
        int(team_count),
        2,
    )

    safe_round = max(
        int(round_number),
        1,
    )

    safe_pick = max(
        min(
            int(pick_in_round),
            safe_team_count,
        ),
        1,
    )

    if (
        draft_type.lower()
        != "snake"
    ):
        return safe_pick

    if safe_round % 2 == 1:
        return safe_pick

    return (
        safe_team_count
        - safe_pick
        + 1
    )


def calculate_turn_from_overall_pick(
    *,
    overall_pick: int,
    team_count: int,
    draft_type: str,
) -> SimulationTurn:
    """Convert an overall pick into complete turn information."""

    safe_overall_pick = max(
        int(overall_pick),
        1,
    )

    safe_team_count = max(
        int(team_count),
        2,
    )

    zero_based_pick = (
        safe_overall_pick - 1
    )

    round_number = (
        zero_based_pick
        // safe_team_count
        + 1
    )

    pick_in_round = (
        zero_based_pick
        % safe_team_count
        + 1
    )

    fantasy_team_number = (
        calculate_team_for_pick(
            team_count=safe_team_count,
            round_number=round_number,
            pick_in_round=pick_in_round,
            draft_type=draft_type,
        )
    )

    direction: Literal[
        "forward",
        "reverse",
    ]

    if (
        draft_type.lower() == "snake"
        and round_number % 2 == 0
    ):
        direction = "reverse"
    else:
        direction = "forward"

    return SimulationTurn(
        round=round_number,
        pick_in_round=pick_in_round,
        overall_pick=safe_overall_pick,
        fantasy_team_number=(
            fantasy_team_number
        ),
        direction=direction,
    )


def generate_draft_order(
    *,
    team_count: int,
    round_count: int,
    draft_type: str,
) -> list[SimulationTurn]:
    """Generate every turn in a fantasy draft."""

    total_picks = (
        max(
            int(team_count),
            2,
        )
        * max(
            int(round_count),
            1,
        )
    )

    return [
        calculate_turn_from_overall_pick(
            overall_pick=overall_pick,
            team_count=team_count,
            draft_type=draft_type,
        )
        for overall_pick
        in range(
            1,
            total_picks + 1,
        )
    ]


# ============================================================================
# SIMULATION SERVICE
# ============================================================================


class DraftSimulationService:
    """Primary service for Fantasy IQ mock drafts."""

    def __init__(
        self,
        database: Session,
        user_id: UUID | None = None,
    ) -> None:
        self.database = database
        self.user_id = user_id

        self.analytics = AnalyticsService(
            database,
        )

    # ========================================================================
    # PHASE 1 — SIMULATION CREATION / STATE
    # ========================================================================

    def create_simulation(
        self,
        *,
        payload: DraftSimulationCreate,
    ) -> DraftSimulationCreateResponse:
        """Create a new persistent mock draft."""

        league = self.database.get(
            FantasyLeague,
            payload.league_id,
        )

        if league is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Fantasy league not found."
                ),
            )

        team_count = max(
            int(
                league.team_count
            ),
            2,
        )

        if (
            payload.draft_position
            > team_count
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Draft position cannot "
                    "exceed league team count."
                ),
            )

        simulation = DraftSimulation(
            owner_user_id=self.user_id,
            league_id=league.id,
            user_team_id=(
                payload.user_team_id
            ),
            name=payload.name,
            season=payload.season,
            draft_position=(
                payload.draft_position
            ),
            current_round=1,
            current_pick=1,
            overall_pick=1,
            status="active",
        )

        try:
            self.database.add(
                simulation,
            )

            self.database.commit()

            self.database.refresh(
                simulation,
            )

        except Exception:
            self.database.rollback()
            raise

        return DraftSimulationCreateResponse(
            simulation=(
                self.build_state_response(
                    simulation
                )
            ),
        )

    def get_simulation(
        self,
        simulation_id: int,
    ) -> DraftSimulation:
        """Load a draft simulation."""

        simulation = self.database.get(
            DraftSimulation,
            simulation_id,
        )

        if simulation is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Draft simulation not found."
                ),
            )

        if self.user_id is not None and simulation.owner_user_id != self.user_id:
            raise HTTPException(
                status_code=404,
                detail="Draft simulation not found.",
            )

        return simulation

    def get_league(
        self,
        simulation: DraftSimulation,
    ) -> FantasyLeague:
        """Load the league associated with a simulation."""

        league = self.database.get(
            FantasyLeague,
            simulation.league_id,
        )

        if league is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Simulation league "
                    "no longer exists."
                ),
            )

        return league

    def get_picks(
        self,
        simulation_id: int,
    ) -> list[DraftSimulationPick]:
        """Return simulation picks in draft order."""

        statement = (
            select(
                DraftSimulationPick
            )
            .where(
                DraftSimulationPick.simulation_id
                == simulation_id
            )
            .order_by(
                DraftSimulationPick.overall_pick
            )
        )

        return list(
            self.database.scalars(
                statement
            ).all()
        )

    def get_drafted_player_ids(
        self,
        simulation_id: int,
    ) -> set[str]:
        """Return every player already drafted."""

        statement = (
            select(
                DraftSimulationPick.player_id
            )
            .where(
                DraftSimulationPick.simulation_id
                == simulation_id
            )
        )

        return set(
            self.database.scalars(
                statement
            ).all()
        )

    def calculate_current_turn(
        self,
        simulation: DraftSimulation,
    ) -> SimulationTurn | None:
        """Return current draft turn."""

        league = self.get_league(
            simulation,
        )

        total_picks = (
            int(
                league.team_count
            )
            * int(
                league.draft_rounds
            )
        )

        if (
            simulation.status
            == "completed"
            or simulation.overall_pick
            > total_picks
        ):
            return None

        return calculate_turn_from_overall_pick(
            overall_pick=(
                simulation.overall_pick
            ),
            team_count=(
                league.team_count
            ),
            draft_type=(
                league.draft_type
            ),
        )

    def build_progress(
        self,
        simulation: DraftSimulation,
    ) -> DraftSimulationProgress:
        """Build draft completion information."""

        league = self.get_league(
            simulation,
        )

        total_picks = (
            int(
                league.team_count
            )
            * int(
                league.draft_rounds
            )
        )

        completed_picks = len(
            self.get_picks(
                simulation.id
            )
        )

        remaining_picks = max(
            total_picks
            - completed_picks,
            0,
        )

        percentage = (
            completed_picks
            / total_picks
            * 100
            if total_picks
            else 0.0
        )

        return DraftSimulationProgress(
            completed_picks=(
                completed_picks
            ),
            total_picks=(
                total_picks
            ),
            remaining_picks=(
                remaining_picks
            ),
            completion_percentage=round(
                percentage,
                2,
            ),
        )

    # ========================================================================
    # LEAGUE / TEAM STATE
    # ========================================================================

    def build_league_context(
        self,
        simulation: DraftSimulation,
    ) -> DraftSimulationLeagueContext:
        """Build simulation league context."""

        league = self.get_league(
            simulation,
        )

        return DraftSimulationLeagueContext(
            league_id=league.id,
            league_name=league.name,
            season=simulation.season,
            scoring_format=(
                league.scoring_format
            ),
            team_count=(
                league.team_count
            ),
            qb_slots=league.qb_slots,
            rb_slots=league.rb_slots,
            wr_slots=league.wr_slots,
            te_slots=league.te_slots,
            flex_slots=league.flex_slots,
            superflex_slots=(
                league.superflex_slots
            ),
            dst_slots=league.dst_slots,
            bench_slots=(
                league.bench_slots
            ),
            ir_slots=league.ir_slots,
            draft_type=(
                league.draft_type
            ),
            draft_rounds=(
                league.draft_rounds
            ),
        )

    def resolve_player_metadata(
        self,
        player_id: str,
    ) -> tuple[
        str | None,
        str | None,
        str | None,
    ]:
        """
        Resolve player display name, position, and NFL team.

        Synthetic DST players use TEAM-DEF-XXX identifiers.
        """

        if player_id.startswith(
            "TEAM-DEF-"
        ):
            team_abbr = (
                player_id
                .replace(
                    "TEAM-DEF-",
                    "",
                    1,
                )
            )

            team = self.database.scalar(
                select(
                    Team
                ).where(
                    Team.team_abbr
                    == team_abbr
                )
            )

            if team is None:
                return (
                    f"{team_abbr} Defense",
                    "DST",
                    team_abbr,
                )

            return (
                f"{team.team_name} Defense",
                "DST",
                team.team_abbr,
            )

        player = self.database.get(
            Player,
            player_id,
        )

        if player is None:
            return (
                None,
                None,
                None,
            )

        return (
            player.display_name,
            normalize_position(
                player.position
            ),
            player.latest_team,
        )

    def resolve_team_bye_week(
        self,
        *,
        season: int,
        nfl_team: str | None,
    ) -> int | None:
        """Return a team's bye week derived from the stored schedule."""
        if not nfl_team:
            return None

        return build_team_bye_weeks(
            database=self.database,
            season=season,
        ).get(nfl_team)

    def build_pick_response(
        self,
        pick: DraftSimulationPick,
    ) -> DraftSimulationPickResponse:
        """Convert a persisted pick into an API response."""

        (
            display_name,
            position,
            nfl_team,
        ) = self.resolve_player_metadata(
            pick.player_id
        )

        return DraftSimulationPickResponse(
            id=pick.id,
            simulation_id=(
                pick.simulation_id
            ),
            player_id=pick.player_id,
            display_name=display_name,
            position=position,
            nfl_team=nfl_team,
            bye_week=self.resolve_team_bye_week(
                season=self.database.get(
                    DraftSimulation,
                    pick.simulation_id,
                ).season,
                nfl_team=nfl_team,
            ),
            fantasy_team_number=(
                pick.fantasy_team_number
            ),
            round=pick.round,
            pick_in_round=(
                pick.pick_in_round
            ),
            overall_pick=(
                pick.overall_pick
            ),
            is_user_pick=(
                pick.is_user_pick
            ),
            pick_source=(
                "user"
                if pick.is_user_pick
                else "cpu"
            ),
            created_at=pick.created_at,
        )

    def build_team_states(
        self,
        simulation: DraftSimulation,
    ) -> list[
        DraftSimulationTeamState
    ]:
        """Build roster state for every simulated team."""

        league = self.get_league(
            simulation,
        )

        picks = self.get_picks(
            simulation.id
        )
        bye_weeks = build_team_bye_weeks(
            database=self.database,
            season=simulation.season,
        )

        picks_by_team: defaultdict[
            int,
            list[DraftSimulationPick],
        ] = defaultdict(
            list
        )

        for pick in picks:
            picks_by_team[
                pick.fantasy_team_number
            ].append(
                pick
            )

        team_states: list[
            DraftSimulationTeamState
        ] = []

        for team_number in range(
            1,
            league.team_count + 1,
        ):
            roster_players: list[
                DraftSimulationTeamRosterPlayer
            ] = []

            position_counts = (
                zero_position_counts()
            )

            for pick in picks_by_team.get(
                team_number,
                [],
            ):
                (
                    display_name,
                    position,
                    nfl_team,
                ) = (
                    self.resolve_player_metadata(
                        pick.player_id
                    )
                )

                clean_position = (
                    normalize_position(
                        position
                    )
                )

                if (
                    clean_position
                    in position_counts
                ):
                    position_counts[
                        clean_position
                    ] += 1

                roster_players.append(
                    DraftSimulationTeamRosterPlayer(
                        player_id=(
                            pick.player_id
                        ),
                        display_name=(
                            display_name
                            or pick.player_id
                        ),
                        position=(
                            clean_position
                            or None
                        ),
                        nfl_team=nfl_team,
                        bye_week=bye_weeks.get(
                            nfl_team or "",
                        ),
                        round=pick.round,
                        overall_pick=(
                            pick.overall_pick
                        ),
                    )
                )

            team_states.append(
                DraftSimulationTeamState(
                    fantasy_team_number=(
                        team_number
                    ),
                    is_user_team=(
                        team_number
                        == simulation.draft_position
                    ),
                    total_players=len(
                        roster_players
                    ),
                    position_counts=(
                        position_counts
                    ),
                    players=roster_players,
                )
            )

        return team_states

    def build_state_response(
        self,
        simulation: DraftSimulation,
    ) -> DraftSimulationStateResponse:
        """Build complete current simulator state."""

        league = self.get_league(
            simulation,
        )

        picks = self.get_picks(
            simulation.id
        )

        current_turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        turn_response = None

        if current_turn is not None:
            turn_response = (
                DraftSimulationTurnState(
                    round=(
                        current_turn.round
                    ),
                    pick_in_round=(
                        current_turn.pick_in_round
                    ),
                    overall_pick=(
                        current_turn.overall_pick
                    ),
                    fantasy_team_number=(
                        current_turn
                        .fantasy_team_number
                    ),
                    is_user_turn=(
                        current_turn
                        .fantasy_team_number
                        == simulation
                        .draft_position
                    ),
                    draft_direction=(
                        current_turn.direction
                    ),
                )
            )

        teams = self.build_team_states(
            simulation
        )

        user_team = next(
            (
                team
                for team in teams
                if team.is_user_team
            ),
            None,
        )

        return DraftSimulationStateResponse(
            id=simulation.id,
            league_id=(
                simulation.league_id
            ),
            user_team_id=(
                simulation.user_team_id
            ),
            name=simulation.name,
            season=simulation.season,
            draft_position=(
                simulation.draft_position
            ),
            current_round=(
                simulation.current_round
            ),
            current_pick=(
                simulation.current_pick
            ),
            overall_pick=(
                simulation.overall_pick
            ),
            status=simulation.status,
            created_at=(
                simulation.created_at
            ),
            updated_at=(
                simulation.updated_at
            ),
            league=(
                self.build_league_context(
                    simulation
                )
            ),
            current_turn=(
                turn_response
            ),
            progress=(
                self.build_progress(
                    simulation
                )
            ),
            picks=[
                self.build_pick_response(
                    pick
                )
                for pick in picks
            ],
            teams=teams,
            user_team=user_team,
            drafted_player_ids=[
                pick.player_id
                for pick in picks
            ],
        )

    # ========================================================================
    # SIMULATED ROSTER ANALYTICS
    # ========================================================================

    def get_team_position_counts(
        self,
        *,
        simulation: DraftSimulation,
        fantasy_team_number: int,
    ) -> dict[str, int]:
        """Return simulated positional counts for a team."""

        counts = zero_position_counts()

        statement = (
            select(
                DraftSimulationPick.player_id
            )
            .where(
                DraftSimulationPick.simulation_id
                == simulation.id,
                DraftSimulationPick.fantasy_team_number
                == fantasy_team_number,
            )
        )

        player_ids = list(
            self.database.scalars(
                statement
            ).all()
        )

        for player_id in player_ids:
            (
                _,
                position,
                _,
            ) = self.resolve_player_metadata(
                player_id
            )

            normalized_position = (
                normalize_position(
                    position
                )
            )

            if (
                normalized_position
                in counts
            ):
                counts[
                    normalized_position
                ] += 1

        return counts

    def calculate_simulated_starter_counts(
        self,
        *,
        roster_counts: dict[str, int],
        starter_requirements: dict[
            str,
            int,
        ],
    ) -> dict[str, int]:
        """Approximate direct starters from simulated roster counts."""

        starter_counts = (
            zero_position_counts()
        )

        for (
            position,
            required,
        ) in (
            starter_requirements.items()
        ):
            starter_counts[
                position
            ] = min(
                roster_counts.get(
                    position,
                    0,
                ),
                required,
            )

        return starter_counts

    def calculate_simulated_open_slots(
        self,
        *,
        roster_counts: dict[str, int],
        starter_requirements: dict[
            str,
            int,
        ],
        flex_slots: int,
        superflex_slots: int,
    ) -> list[str]:
        """Approximate unfilled league starter slots."""

        open_slots: list[str] = []

        starter_counts = (
            self.calculate_simulated_starter_counts(
                roster_counts=(
                    roster_counts
                ),
                starter_requirements=(
                    starter_requirements
                ),
            )
        )

        for (
            position,
            required,
        ) in (
            starter_requirements.items()
        ):
            current = (
                starter_counts.get(
                    position,
                    0,
                )
            )

            for index in range(
                current + 1,
                required + 1,
            ):
                open_slots.append(
                    f"{position}-{index}"
                )

        direct_flex_use = (
            min(
                roster_counts.get(
                    "RB",
                    0,
                ),
                starter_requirements.get(
                    "RB",
                    0,
                ),
            )
            + min(
                roster_counts.get(
                    "WR",
                    0,
                ),
                starter_requirements.get(
                    "WR",
                    0,
                ),
            )
            + min(
                roster_counts.get(
                    "TE",
                    0,
                ),
                starter_requirements.get(
                    "TE",
                    0,
                ),
            )
        )

        flex_eligible_total = (
            roster_counts.get(
                "RB",
                0,
            )
            + roster_counts.get(
                "WR",
                0,
            )
            + roster_counts.get(
                "TE",
                0,
            )
        )

        available_for_flex = max(
            flex_eligible_total
            - direct_flex_use,
            0,
        )

        filled_flex = min(
            available_for_flex,
            flex_slots,
        )

        for index in range(
            filled_flex + 1,
            flex_slots + 1,
        ):
            open_slots.append(
                f"FLEX-{index}"
            )

        direct_superflex_use = sum(
            min(
                roster_counts.get(
                    position,
                    0,
                ),
                starter_requirements.get(
                    position,
                    0,
                ),
            )
            for position
            in (
                "QB",
                "RB",
                "WR",
                "TE",
            )
        )

        superflex_eligible_total = sum(
            roster_counts.get(
                position,
                0,
            )
            for position
            in (
                "QB",
                "RB",
                "WR",
                "TE",
            )
        )

        remaining_after_direct = max(
            superflex_eligible_total
            - direct_superflex_use
            - filled_flex,
            0,
        )

        filled_superflex = min(
            remaining_after_direct,
            superflex_slots,
        )

        for index in range(
            filled_superflex + 1,
            superflex_slots + 1,
        ):
            open_slots.append(
                f"SUPERFLEX-{index}"
            )

        return open_slots

    def build_simulated_roster_context(
        self,
        *,
        simulation: DraftSimulation,
        fantasy_team_number: int,
    ) -> SimulationRosterContext:
        """Build league-aware roster context for a simulated team."""

        league_config = (
            self.analytics.get_league_config(
                league_id=(
                    simulation.league_id
                )
            )
        )

        starter_requirements = (
            build_starter_requirements(
                league_config
            )
        )

        roster_counts = (
            self.get_team_position_counts(
                simulation=simulation,
                fantasy_team_number=(
                    fantasy_team_number
                ),
            )
        )

        starter_counts = (
            self.calculate_simulated_starter_counts(
                roster_counts=(
                    roster_counts
                ),
                starter_requirements=(
                    starter_requirements
                ),
            )
        )

        open_slots = (
            self.calculate_simulated_open_slots(
                roster_counts=(
                    roster_counts
                ),
                starter_requirements=(
                    starter_requirements
                ),
                flex_slots=(
                    league_config.flex_slots
                ),
                superflex_slots=(
                    league_config
                    .superflex_slots
                ),
            )
        )

        need_scores = (
            calculate_team_position_needs(
                position_counts=(
                    roster_counts
                ),
                starter_counts=(
                    starter_counts
                ),
                open_starter_slots=(
                    open_slots
                ),
                starter_requirements=(
                    starter_requirements
                ),
            )
        )

        position_needs: list[
            PositionNeed
        ] = []

        for (
            position,
            required,
        ) in (
            starter_requirements.items()
        ):
            current_total = (
                roster_counts.get(
                    position,
                    0,
                )
            )

            current_starters = (
                starter_counts.get(
                    position,
                    0,
                )
            )

            position_needs.append(
                PositionNeed(
                    position=position,
                    required_starters=(
                        required
                    ),
                    current_starters=(
                        current_starters
                    ),
                    current_total=(
                        current_total
                    ),
                    open_starter_slots=max(
                        required
                        - current_starters,
                        0,
                    ),
                    need_score=float(
                        need_scores.get(
                            position,
                            0.0,
                        )
                    ),
                )
            )

        return SimulationRosterContext(
            fantasy_team_number=(
                fantasy_team_number
            ),
            roster_counts=(
                roster_counts
            ),
            starter_counts=(
                starter_counts
            ),
            open_starter_slots=(
                open_slots
            ),
            position_needs=(
                position_needs
            ),
        )

    # ========================================================================
    # DRAFT BOARD
    # ========================================================================

    def build_simulation_board(
        self,
        *,
        simulation: DraftSimulation,
        fantasy_team_number: int,
    ):
        """Build Draft Assistant rankings for one simulated team."""

        league = self.get_league(
            simulation,
        )

        scoring_format = (
            league.scoring_format
        )

        drafted_player_ids = (
            self.get_drafted_player_ids(
                simulation.id
            )
        )

        replacement_levels = (
            self.analytics.get_replacement_levels(
                season=(
                    simulation.season
                ),
                season_type="REG",
                scoring_format=(
                    scoring_format
                ),
                league_id=(
                    simulation.league_id
                ),
            )
        )

        candidates = (
            fetch_draft_candidates(
                database=self.database,
                analytics_service=(
                    self.analytics
                ),
                season=(
                    simulation.season
                ),
                scoring_format=(
                    scoring_format
                ),
                replacement_levels=(
                    replacement_levels
                ),
                drafted_player_ids=(
                    drafted_player_ids
                ),
            )
        )

        roster_context = (
            self.build_simulated_roster_context(
                simulation=simulation,
                fantasy_team_number=(
                    fantasy_team_number
                ),
            )
        )

        candidates = (
            filter_draft_candidates_for_roster_limits(
                candidates=candidates,
                roster_counts=(
                    roster_context
                    .roster_counts
                ),
            )
        )

        scarcity_bonuses = (
            calculate_positional_scarcity_bonuses(
                candidates
            )
        )

        need_lookup = {
            need.position: float(
                need.need_score
            )
            for need
            in roster_context.position_needs
        }

        turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        draft_round = (
            turn.round
            if turn is not None
            else league.draft_rounds
        )

        players = [
            build_draft_board_player(
                candidate=candidate,
                roster_counts=(
                    roster_context
                    .roster_counts
                ),
                position_needs=(
                    roster_context
                    .position_needs
                ),
                need_lookup=(
                    need_lookup
                ),
                scarcity_bonus=(
                    scarcity_bonuses.get(
                        candidate.player_id,
                        0.0,
                    )
                ),
                draft_round=(
                    draft_round
                ),
                round_count=(
                    league.draft_rounds
                ),
                open_starter_slot_names=(
                    roster_context
                    .open_starter_slots
                ),
            )
            for candidate
            in candidates
        ]

        players.sort(
            key=lambda player: (
                -player.draft_score,
                -player.base_draft_value,
                -player.fantasy_points_per_game,
                player.display_name,
            )
        )

        return (
            players,
            replacement_levels,
            roster_context,
        )

    # ========================================================================
    # PHASE 2 — CPU DRAFTING
    # ========================================================================

    def get_cpu_opponent_style(
        self,
        *,
        simulation_id: int,
        fantasy_team_number: int,
    ) -> OpponentStyle:
        """
        Assign a stable CPU drafting personality.

        The same simulated team keeps the same style after refresh/resume.
        """

        digest = sha256(
            (
                f"{simulation_id}:"
                f"{fantasy_team_number}"
            ).encode(
                "utf-8"
            )
        ).hexdigest()

        index = (
            int(
                digest[:8],
                16,
            )
            % len(
                OPPONENT_STYLES
            )
        )

        return OPPONENT_STYLES[
            index
        ]

    def stable_random_variation(
        self,
        *,
        simulation_id: int,
        overall_pick: int,
        player_id: str,
    ) -> float:
        """Return deterministic pseudo-random CPU variation."""

        digest = sha256(
            (
                f"{simulation_id}:"
                f"{overall_pick}:"
                f"{player_id}"
            ).encode(
                "utf-8"
            )
        ).hexdigest()

        raw_value = (
            int(
                digest[:8],
                16,
            )
            / 0xFFFFFFFF
        )

        centered = (
            raw_value
            * 2.0
            - 1.0
        )

        return round(
            centered
            * CPU_RANDOM_VARIATION,
            2,
        )

    def calculate_style_adjustment(
        self,
        *,
        style: OpponentStyle,
        position: str,
        round_number: int,
    ) -> float:
        """Return opponent-personality adjustment."""

        position = normalize_position(
            position
        )

        if style == "best_player":
            return 0.0

        if style == "rb_heavy":
            if position == "RB":
                return 5.0

        if style == "wr_heavy":
            if position == "WR":
                return 5.0

        if style == "early_qb":
            if (
                position == "QB"
                and round_number <= 5
            ):
                return 6.0

        if style == "late_qb":
            if (
                position == "QB"
                and round_number <= 7
            ):
                return -8.0

        if style == "zero_rb":
            if (
                position == "RB"
                and round_number <= 5
            ):
                return -7.0

            if (
                position == "WR"
                and round_number <= 5
            ):
                return 4.0

        return 0.0

    def select_cpu_player(
        self,
        *,
        simulation: DraftSimulation,
        fantasy_team_number: int,
    ) -> tuple[
        Any,
        DraftSimulationCPUDecision,
    ]:
        """Choose one CPU draft pick."""

        (
            board,
            _,
            roster_context,
        ) = self.build_simulation_board(
            simulation=simulation,
            fantasy_team_number=(
                fantasy_team_number
            ),
        )

        if not board:
            raise HTTPException(
                status_code=400,
                detail=(
                    "No draftable players "
                    "remain."
                ),
            )

        turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        if turn is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Draft is already complete."
                ),
            )

        style = (
            self.get_cpu_opponent_style(
                simulation_id=(
                    simulation.id
                ),
                fantasy_team_number=(
                    fantasy_team_number
                ),
            )
        )

        candidates = board[
            :CPU_CANDIDATE_POOL_SIZE
        ]

        scored_candidates: list[
            tuple[
                float,
                Any,
                float,
                float,
            ]
        ] = []

        need_lookup = {
            need.position: (
                float(
                    need.need_score
                )
            )
            for need
            in roster_context.position_needs
        }

        for player in candidates:
            random_variation = (
                self.stable_random_variation(
                    simulation_id=(
                        simulation.id
                    ),
                    overall_pick=(
                        turn.overall_pick
                    ),
                    player_id=(
                        player.player_id
                    ),
                )
            )

            style_adjustment = (
                self.calculate_style_adjustment(
                    style=style,
                    position=(
                        player.position
                    ),
                    round_number=(
                        turn.round
                    ),
                )
            )

            roster_need_adjustment = (
                need_lookup.get(
                    player.position or "",
                    0.0,
                )
                * 0.35
            )

            final_score = (
                player.draft_score
                + random_variation
                + style_adjustment
                + roster_need_adjustment
            )

            scored_candidates.append(
                (
                    final_score,
                    player,
                    random_variation,
                    style_adjustment,
                )
            )

        scored_candidates.sort(
            key=lambda item: (
                -item[0],
                -item[1].draft_score,
                item[1].display_name,
            )
        )

        (
            final_score,
            selected_player,
            random_variation,
            style_adjustment,
        ) = scored_candidates[0]

        decision = (
            DraftSimulationCPUDecision(
                fantasy_team_number=(
                    fantasy_team_number
                ),
                selected_player_id=(
                    selected_player.player_id
                ),
                selected_player_name=(
                    selected_player.display_name
                ),
                position=(
                    selected_player.position
                ),
                base_draft_score=(
                    selected_player.draft_score
                ),
                roster_need_adjustment=round(
                    roster_need_adjustment,
                    2,
                ),
                random_variation=(
                    random_variation
                ),
                final_simulation_score=round(
                    final_score,
                    2,
                ),
                reason=(
                    f"CPU style '{style}' selected "
                    f"{selected_player.display_name} "
                    f"using draft value, roster need, "
                    f"round strategy, and controlled variation."
                ),
            )
        )

        return (
            selected_player,
            decision,
        )

    # ========================================================================
    # PICK PERSISTENCE
    # ========================================================================

    def persist_pick(
        self,
        *,
        simulation: DraftSimulation,
        player_id: str,
        is_user_pick: bool,
    ) -> DraftSimulationPick:
        """Persist the current draft selection and advance the clock."""

        turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        if turn is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Draft is already complete."
                ),
            )

        already_drafted = (
            self.database.scalar(
                select(
                    DraftSimulationPick.id
                ).where(
                    DraftSimulationPick.simulation_id
                    == simulation.id,
                    DraftSimulationPick.player_id
                    == player_id,
                )
            )
        )

        if already_drafted:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Player has already been "
                    "drafted in this simulation."
                ),
            )

        (
            _,
            selected_position,
            _,
        ) = self.resolve_player_metadata(
            player_id
        )
        normalized_selected_position = (
            normalize_position(
                selected_position
            )
        )

        if (
            normalized_selected_position
            in SINGLE_ROSTER_SPECIALIST_POSITIONS
            and self.get_team_position_counts(
                simulation=simulation,
                fantasy_team_number=(
                    turn.fantasy_team_number
                ),
            ).get(
                normalized_selected_position,
                0,
            )
            >= 1
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Fantasy teams can only draft "
                    f"one {normalized_selected_position}."
                ),
            )

        pick = DraftSimulationPick(
            simulation_id=(
                simulation.id
            ),
            player_id=player_id,
            fantasy_team_number=(
                turn.fantasy_team_number
            ),
            round=turn.round,
            pick_in_round=(
                turn.pick_in_round
            ),
            overall_pick=(
                turn.overall_pick
            ),
            is_user_pick=(
                is_user_pick
            ),
        )

        self.database.add(
            pick
        )

        simulation.overall_pick += 1

        league = self.get_league(
            simulation
        )

        total_picks = (
            league.team_count
            * league.draft_rounds
        )

        if (
            simulation.overall_pick
            > total_picks
        ):
            simulation.status = (
                "completed"
            )

            simulation.current_round = (
                league.draft_rounds
            )

            simulation.current_pick = (
                league.team_count
            )

        else:
            next_turn = (
                calculate_turn_from_overall_pick(
                    overall_pick=(
                        simulation.overall_pick
                    ),
                    team_count=(
                        league.team_count
                    ),
                    draft_type=(
                        league.draft_type
                    ),
                )
            )

            simulation.current_round = (
                next_turn.round
            )

            simulation.current_pick = (
                next_turn.pick_in_round
            )

        try:
            self.database.commit()

            self.database.refresh(
                pick
            )

            self.database.refresh(
                simulation
            )

        except Exception:
            self.database.rollback()
            raise

        return pick

    # ========================================================================
    # CPU ADVANCE
    # ========================================================================

    def advance_until_user_pick(
        self,
        *,
        simulation_id: int,
        max_cpu_picks: int = 100,
    ) -> DraftSimulationAdvanceResponse:
        """Automatically simulate CPU picks until the user's turn."""

        simulation = self.get_simulation(
            simulation_id
        )

        safe_max_cpu_picks = min(
            max(
                int(
                    max_cpu_picks
                ),
                1,
            ),
            MAX_CPU_PICKS_PER_ADVANCE,
        )

        cpu_decisions: list[
            DraftSimulationCPUDecision
        ] = []

        cpu_picks_made = 0

        while (
            simulation.status
            == "active"
            and cpu_picks_made
            < safe_max_cpu_picks
        ):
            turn = (
                self.calculate_current_turn(
                    simulation
                )
            )

            if turn is None:
                break

            if (
                turn.fantasy_team_number
                == simulation.draft_position
            ):
                break

            (
                selected_player,
                decision,
            ) = (
                self.select_cpu_player(
                    simulation=simulation,
                    fantasy_team_number=(
                        turn.fantasy_team_number
                    ),
                )
            )

            self.persist_pick(
                simulation=simulation,
                player_id=(
                    selected_player.player_id
                ),
                is_user_pick=False,
            )

            cpu_decisions.append(
                decision
            )

            cpu_picks_made += 1

        simulation = (
            self.get_simulation(
                simulation_id
            )
        )

        current_turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        reached_user_turn = (
            current_turn is not None
            and current_turn
            .fantasy_team_number
            == simulation.draft_position
        )

        return DraftSimulationAdvanceResponse(
            simulation=(
                self.build_state_response(
                    simulation
                )
            ),
            cpu_picks_made=(
                cpu_picks_made
            ),
            cpu_decisions=(
                cpu_decisions
            ),
            reached_user_turn=(
                reached_user_turn
            ),
            draft_completed=(
                simulation.status
                == "completed"
            ),
        )

    # ========================================================================
    # PHASE 3 — USER PICK
    # ========================================================================

    def draft_user_player(
        self,
        *,
        simulation_id: int,
        player_id: str,
    ) -> DraftSimulationUserPickResponse:
        """Draft one player for the user's simulated team."""

        simulation = self.get_simulation(
            simulation_id
        )

        if (
            simulation.status
            != "active"
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Draft is not active."
                ),
            )

        turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        if turn is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Draft is complete."
                ),
            )

        if (
            turn.fantasy_team_number
            != simulation.draft_position
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "It is not currently "
                    "the user's turn."
                ),
            )

        (
            board,
            _,
            _,
        ) = self.build_simulation_board(
            simulation=simulation,
            fantasy_team_number=(
                simulation.draft_position
            ),
        )

        available_ids = {
            player.player_id
            for player in board
        }

        if player_id not in available_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Selected player is not "
                    "currently draftable."
                ),
            )

        pick = self.persist_pick(
            simulation=simulation,
            player_id=player_id,
            is_user_pick=True,
        )

        return DraftSimulationUserPickResponse(
            simulation=(
                self.build_state_response(
                    simulation
                )
            ),
            pick=(
                self.build_pick_response(
                    pick
                )
            ),
        )

    # ========================================================================
    # PHASE 4 — RECOMMENDATION / RESUME
    # ========================================================================

    def get_user_recommendation(
        self,
        *,
        simulation_id: int,
    ) -> DraftSimulationRecommendationResponse:
        """Return Draft Assistant recommendation at the user's current turn."""

        simulation = self.get_simulation(
            simulation_id
        )

        turn = (
            self.calculate_current_turn(
                simulation
            )
        )

        if turn is None:
            return (
                DraftSimulationRecommendationResponse(
                    simulation_id=(
                        simulation.id
                    ),
                    is_user_turn=False,
                    recommendation=None,
                    message=(
                        "Draft is complete."
                    ),
                )
            )

        if (
            turn.fantasy_team_number
            != simulation.draft_position
        ):
            return (
                DraftSimulationRecommendationResponse(
                    simulation_id=(
                        simulation.id
                    ),
                    is_user_turn=False,
                    recommendation=None,
                    message=(
                        "Advance the simulation "
                        "until the user's next pick."
                    ),
                )
            )

        (
            board_players,
            replacement_levels,
            roster_context,
        ) = self.build_simulation_board(
            simulation=simulation,
            fantasy_team_number=(
                simulation.draft_position
            ),
        )

        if not board_players:
            return (
                DraftSimulationRecommendationResponse(
                    simulation_id=(
                        simulation.id
                    ),
                    is_user_turn=True,
                    recommendation=None,
                    message=(
                        "No draftable players remain."
                    ),
                )
            )

        # Import locally to avoid unnecessary package coupling.
        from schemas.draft_assistant import (
            DraftBoardResponse,
        )
        from services.draft_assistant import (
            RosterContext,
        )

        ranked_players = [
            player.model_copy(
                update={
                    "rank": index,
                }
            )
            for index, player
            in enumerate(
                board_players,
                start=1,
            )
        ]

        league = self.get_league(
            simulation
        )

        board_response = (
            DraftBoardResponse(
                season=(
                    simulation.season
                ),
                scoring_format=(
                    league.scoring_format
                ),
                total_players=len(
                    ranked_players
                ),
                replacement_levels=(
                    replacement_levels
                ),
                players=(
                    ranked_players
                ),
            )
        )

        total_starter_slots = len(
            build_starter_slots(
                self.analytics
                .get_league_config(
                    league_id=(
                        simulation.league_id
                    )
                )
            )
        )

        filled_starters = max(
            total_starter_slots
            - len(
                roster_context
                .open_starter_slots
            ),
            0,
        )

        draft_roster_context = (
            RosterContext(
                roster_counts=(
                    roster_context
                    .roster_counts
                ),
                starter_counts=(
                    roster_context
                    .starter_counts
                ),
                position_needs=(
                    roster_context
                    .position_needs
                ),
                strongest_position=(
                    self.determine_simulated_strongest_position(
                        roster_context
                        .roster_counts
                    )
                ),
                weakest_position=(
                    self.determine_simulated_weakest_position(
                        roster_context
                        .position_needs
                    )
                ),
                starter_completion=(
                    f"{filled_starters}/"
                    f"{total_starter_slots} "
                    "starters filled"
                ),
                bench_depth_label=(
                    self.calculate_simulated_bench_label(
                        simulation=(
                            simulation
                        ),
                        fantasy_team_number=(
                            simulation
                            .draft_position
                        ),
                    )
                ),
                open_starter_slots=len(
                    roster_context
                    .open_starter_slots
                ),
                open_starter_slot_names=tuple(
                    roster_context
                    .open_starter_slots
                ),
                estimated_team_points=0.0,
            )
        )

        recommendation = (
            build_draft_recommendation_response(
                board=board_response,
                roster_context=(
                    draft_roster_context
                ),
                draft_round=(
                    turn.round
                ),
                pick=(
                    turn.overall_pick
                ),
            )
        )

        return DraftSimulationRecommendationResponse(
            simulation_id=(
                simulation.id
            ),
            is_user_turn=True,
            recommendation=(
                recommendation.model_dump(
                    mode="json"
                )
            ),
            message=(
                "Fantasy IQ recommendation "
                "generated successfully."
            ),
        )

    def determine_simulated_strongest_position(
        self,
        counts: dict[str, int],
    ) -> str | None:
        """Return rough strongest roster position by relative depth."""

        weighted_depth: dict[
            str,
            float,
        ] = {}

        for (
            position,
            count,
        ) in counts.items():
            if count <= 0:
                continue

            priority = (
                POSITION_PRIORITY_WEIGHTS.get(
                    position,
                    1.0,
                )
            )

            weighted_depth[
                position
            ] = (
                count
                / max(
                    priority,
                    0.1,
                )
            )

        if not weighted_depth:
            return None

        return max(
            weighted_depth,
            key=weighted_depth.get,
        )

    def determine_simulated_weakest_position(
        self,
        needs: list[
            PositionNeed
        ],
    ) -> str | None:
        """Return simulated roster's biggest positional need."""

        meaningful = [
            need
            for need in needs
            if need.need_score > 0
        ]

        if not meaningful:
            return None

        return max(
            meaningful,
            key=lambda need: (
                need.need_score,
                need.open_starter_slots,
            ),
        ).position

    def calculate_simulated_bench_label(
        self,
        *,
        simulation: DraftSimulation,
        fantasy_team_number: int,
    ) -> str:
        """Return simple bench completion label."""

        league = self.get_league(
            simulation
        )

        # SQLAlchemy Select does not expose count() directly.
        # Use persisted picks instead.
        total_rostered = len(
            [
                pick
                for pick
                in self.get_picks(
                    simulation.id
                )
                if (
                    pick.fantasy_team_number
                    == fantasy_team_number
                )
            ]
        )

        league_config = (
            self.analytics.get_league_config(
                league_id=(
                    simulation.league_id
                )
            )
        )

        starter_count = len(
            build_starter_slots(
                league_config
            )
        )

        bench_players = max(
            total_rostered
            - starter_count,
            0,
        )

        if bench_players == 0:
            return "Incomplete"

        if (
            bench_players
            >= league.bench_slots
        ):
            return "Complete"

        percentage = (
            bench_players
            / max(
                league.bench_slots,
                1,
            )
        )

        if percentage >= 0.75:
            return "Strong"

        if percentage >= 0.4:
            return "Average"

        return "Weak"

    # ========================================================================
    # PHASE 5 — UNDO / RESET / COMPLETION
    # ========================================================================

    def undo_last_pick(
        self,
        *,
        simulation_id: int,
    ) -> DraftSimulationStateResponse:
        """Undo the most recent simulated pick."""

        simulation = self.get_simulation(
            simulation_id
        )

        last_pick = self.database.scalar(
            select(
                DraftSimulationPick
            )
            .where(
                DraftSimulationPick.simulation_id
                == simulation.id
            )
            .order_by(
                DraftSimulationPick
                .overall_pick
                .desc()
            )
            .limit(
                1
            )
        )

        if last_pick is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "There are no picks to undo."
                ),
            )

        restored_pick = (
            last_pick.overall_pick
        )

        try:
            self.database.delete(
                last_pick
            )

            simulation.overall_pick = (
                restored_pick
            )

            league = self.get_league(
                simulation
            )

            restored_turn = (
                calculate_turn_from_overall_pick(
                    overall_pick=(
                        restored_pick
                    ),
                    team_count=(
                        league.team_count
                    ),
                    draft_type=(
                        league.draft_type
                    ),
                )
            )

            simulation.current_round = (
                restored_turn.round
            )

            simulation.current_pick = (
                restored_turn.pick_in_round
            )

            simulation.status = (
                "active"
            )

            self.database.commit()

            self.database.refresh(
                simulation
            )

        except Exception:
            self.database.rollback()
            raise

        return self.build_state_response(
            simulation
        )

    def reset_simulation(
        self,
        *,
        simulation_id: int,
    ) -> DraftSimulationStateResponse:
        """Reset a simulation back to pick one."""

        simulation = self.get_simulation(
            simulation_id
        )

        try:
            self.database.execute(
                delete(
                    DraftSimulationPick
                ).where(
                    DraftSimulationPick.simulation_id
                    == simulation.id
                )
            )

            simulation.current_round = 1
            simulation.current_pick = 1
            simulation.overall_pick = 1
            simulation.status = "active"

            self.database.commit()

            self.database.refresh(
                simulation
            )

        except Exception:
            self.database.rollback()
            raise

        return self.build_state_response(
            simulation
        )

    def cancel_simulation(
        self,
        *,
        simulation_id: int,
    ) -> DraftSimulationStateResponse:
        """Cancel an active simulation."""

        simulation = self.get_simulation(
            simulation_id
        )

        simulation.status = (
            "cancelled"
        )

        try:
            self.database.commit()

            self.database.refresh(
                simulation
            )

        except Exception:
            self.database.rollback()
            raise

        return self.build_state_response(
            simulation
        )

    # ========================================================================
    # PHASE 6 — DRAFT GRADING
    # ========================================================================

    def grade_user_draft(
        self,
        *,
        simulation_id: int,
    ) -> dict[str, Any]:
        """
        Return a transparent V1 mock-draft grade.

        This grade is intentionally deterministic and does not claim to
        predict season outcomes.
        """

        simulation = self.get_simulation(
            simulation_id
        )

        roster_context = (
            self.build_simulated_roster_context(
                simulation=simulation,
                fantasy_team_number=(
                    simulation.draft_position
                ),
            )
        )

        league_config = (
            self.analytics.get_league_config(
                league_id=(
                    simulation.league_id
                )
            )
        )

        starter_slots = (
            build_starter_slots(
                league_config
            )
        )

        open_slots = len(
            roster_context
            .open_starter_slots
        )

        total_slots = max(
            len(
                starter_slots
            ),
            1,
        )

        starter_completion_score = (
            (
                total_slots
                - open_slots
            )
            / total_slots
            * 100
        )

        need_values = [
            float(
                need.need_score
            )
            for need
            in roster_context.position_needs
        ]

        max_remaining_need = max(
            need_values,
            default=0.0,
        )

        balance_score = clamp(
            100.0
            - max_remaining_need
            * 4.0,
            0.0,
            100.0,
        )

        user_picks = [
            pick
            for pick in self.get_picks(
                simulation.id
            )
            if pick.is_user_pick
        ]

        roster_size_target = (
            len(
                starter_slots
            )
            + league_config.bench_slots
        )

        roster_completion_score = (
            min(
                len(
                    user_picks
                )
                / max(
                    roster_size_target,
                    1,
                ),
                1.0,
            )
            * 100
        )

        final_score = round(
            (
                starter_completion_score
                * 0.45
                + balance_score
                * 0.35
                + roster_completion_score
                * 0.20
            ),
            2,
        )

        if final_score >= 90:
            grade = "A"

        elif final_score >= 80:
            grade = "B"

        elif final_score >= 70:
            grade = "C"

        elif final_score >= 60:
            grade = "D"

        else:
            grade = "F"

        return {
            "simulation_id": (
                simulation.id
            ),
            "grade": grade,
            "score": final_score,
            "starter_completion_score": round(
                starter_completion_score,
                2,
            ),
            "roster_balance_score": round(
                balance_score,
                2,
            ),
            "roster_completion_score": round(
                roster_completion_score,
                2,
            ),
            "biggest_remaining_need": (
                self.determine_simulated_weakest_position(
                    roster_context
                    .position_needs
                )
            ),
            "note": (
                "Draft grade is based on roster "
                "construction and league-aware "
                "analytics, not a prediction of "
                "future season results."
            ),
        }

    # ========================================================================
    # PHASE 7 — SUMMARY / OPPONENT PERSONALITIES
    # ========================================================================

    def get_opponent_styles(
        self,
        *,
        simulation_id: int,
    ) -> dict[int, str]:
        """Return stable CPU draft personalities."""

        simulation = self.get_simulation(
            simulation_id
        )

        league = self.get_league(
            simulation
        )

        return {
            team_number: (
                "user"
                if (
                    team_number
                    == simulation
                    .draft_position
                )
                else (
                    self.get_cpu_opponent_style(
                        simulation_id=(
                            simulation.id
                        ),
                        fantasy_team_number=(
                            team_number
                        ),
                    )
                )
            )
            for team_number
            in range(
                1,
                league.team_count + 1,
            )
        }

    def build_summary(
        self,
        *,
        simulation_id: int,
    ) -> DraftSimulationSummary:
        """Build compact draft summary."""

        simulation = self.get_simulation(
            simulation_id
        )

        picks = self.get_picks(
            simulation.id
        )

        teams = self.build_team_states(
            simulation
        )

        user_team = next(
            (
                team
                for team in teams
                if team.is_user_team
            ),
            None,
        )

        user_pick_count = sum(
            1
            for pick in picks
            if pick.is_user_pick
        )

        return DraftSimulationSummary(
            simulation_id=(
                simulation.id
            ),
            name=simulation.name,
            league_id=(
                simulation.league_id
            ),
            season=(
                simulation.season
            ),
            draft_position=(
                simulation.draft_position
            ),
            status=(
                simulation.status
            ),
            total_picks=len(
                picks
            ),
            user_pick_count=(
                user_pick_count
            ),
            user_roster=(
                user_team
            ),
            created_at=(
                simulation.created_at
            ),
            updated_at=(
                simulation.updated_at
            ),
        )
from uuid import UUID
