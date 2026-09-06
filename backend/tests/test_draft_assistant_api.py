"""Tests for Draft Assistant V1 backend routes and scoring context."""

import os
import unittest

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes.draft_assistant import (
    apply_draft_ai_final_decision,
    build_compact_draft_player,
    create_session,
    get_draft_board,
    get_session,
    recommend_draft_pick,
    record_pick,
    undo_latest_pick,
)
from api.routes.ai_advisor import (
    analyze_draft,
)
from app.database import Base
from models.draft_session import DraftSession
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.game import Game
from models.player import Player
from models.player_projection_2026 import PlayerProjection2026
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.draft_assistant import (
    DraftPickCreate,
    DraftRecommendationRequest,
    DraftSessionCreate,
)
from schemas.ai_advisor import (
    AIDraftAnalysisRequest,
    AIAdvisorResponse,
    AIAdvisorResult,
)
from services.ai_advisor.decision import (
    resolve_trade_override_action,
)


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def team(abbr: str, name: str) -> Team:
    """Build a required NFL team row."""
    return Team(
        team_abbr=abbr,
        team_name=name,
    )


def player(
    gsis_id: str,
    name: str,
    position: str,
    latest_team: str = "BUF",
) -> Player:
    """Build a required NFL player row."""
    return Player(
        gsis_id=gsis_id,
        display_name=name,
        position=position,
        latest_team=latest_team,
    )


def game(game_id: str = "2025_01_BUF_MIA") -> Game:
    """Build a required game row."""
    return Game(
        game_id=game_id,
        season=2025,
        game_type="REG",
        week=1,
        away_team="BUF",
        home_team="MIA",
    )


def scheduled_game(
    *,
    season: int,
    week: int,
    away_team: str,
    home_team: str,
) -> Game:
    """Build a regular-season schedule row."""
    return Game(
        game_id=(
            f"{season}_{week:02d}_{away_team}_{home_team}"
        ),
        season=season,
        game_type="REG",
        week=week,
        away_team=away_team,
        home_team=home_team,
    )


def weekly_stat(
    *,
    player_id: str,
    position: str,
    fantasy_points: float,
    fantasy_points_ppr: float | None = None,
    game_id: str = "2025_01_BUF_MIA",
    attempts: int = 0,
    carries: int = 0,
    targets: int = 0,
    kicking_fg_made: int = 0,
    kicking_fg_attempts: int = 0,
    kicking_fg_made_40_49: int = 0,
    kicking_fg_made_50_59: int = 0,
    kicking_fg_made_60_plus: int = 0,
    kicking_xp_made: int = 0,
    kicking_xp_attempts: int = 0,
    team_abbr: str = "BUF",
    opponent_team: str = "MIA",
) -> WeeklyFantasyStat:
    """Build one fantasy-stat row with safe defaults."""
    return WeeklyFantasyStat(
        player_id=player_id,
        game_id=game_id,
        season=2025,
        week=1,
        season_type="REG",
        team=team_abbr,
        opponent_team=opponent_team,
        position=position,
        attempts=attempts,
        completions=0,
        passing_yards=0,
        passing_tds=0,
        passing_interceptions=0,
        carries=carries,
        rushing_yards=0,
        rushing_tds=0,
        targets=targets,
        receptions=0,
        receiving_yards=0,
        receiving_tds=0,
        kicking_fg_made=kicking_fg_made,
        kicking_fg_attempts=kicking_fg_attempts,
        kicking_fg_missed=max(
            kicking_fg_attempts
            - kicking_fg_made,
            0,
        ),
        kicking_fg_made_0_19=0,
        kicking_fg_made_20_29=0,
        kicking_fg_made_30_39=0,
        kicking_fg_made_40_49=kicking_fg_made_40_49,
        kicking_fg_made_50_59=kicking_fg_made_50_59,
        kicking_fg_made_60_plus=kicking_fg_made_60_plus,
        kicking_xp_made=kicking_xp_made,
        kicking_xp_attempts=kicking_xp_attempts,
        kicking_xp_missed=max(
            kicking_xp_attempts
            - kicking_xp_made,
            0,
        ),
        fantasy_points=fantasy_points,
        fantasy_points_ppr=(
            fantasy_points
            if fantasy_points_ppr is None
            else fantasy_points_ppr
        ),
    )


def projection_2026(
    *,
    player_id: str,
    position: str,
    projected_ppg: float | None,
    previous_season_ppg: float | None = None,
    overall_rank: int | None = None,
    tier: int | None = None,
    position_rank: str | None = None,
    adp: float | None = None,
    adp_difference: float | None = None,
) -> PlayerProjection2026:
    """Build one uploaded 2026 PPR projection row."""
    return PlayerProjection2026(
        player_id=player_id,
        season=2026,
        source="2026_upload",
        scoring_format="ppr",
        overall_rank=overall_rank,
        tier=tier,
        position=position,
        position_rank=position_rank,
        adp=adp,
        projected_ppg=projected_ppg,
        previous_season_ppg=previous_season_ppg,
        adp_difference=adp_difference,
    )


def build_ai_response(
    *,
    agreement: str,
    confidence: float,
    recommended_player_id: str | None = None,
    trade_action: str | None = None,
) -> AIAdvisorResponse:
    """Build one validated AI response for override tests."""
    return AIAdvisorResponse(
        provider="mock",
        model=None,
        processing_time_seconds=0.01,
        cached=False,
        result=AIAdvisorResult(
            decision="Test decision",
            agreement_with_algorithm=agreement,
            summary="Test summary",
            key_reasons=["Test reason"],
            risks=[],
            context_that_mattered=[],
            confidence=confidence,
            recommended_player_id=recommended_player_id,
            trade_action=trade_action,
        ),
        evidence={},
    )


class DraftAssistantApiTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

        self.database = TestingSessionLocal()
        self.database.add_all(
            [
                team("BUF", "Buffalo Bills"),
                team("MIA", "Miami Dolphins"),
                game(),
                player("QB-HIGH", "Elite Quarterback", "QB"),
                player("QB-LOW", "Replacement Quarterback", "QB"),
                player("QB-LATE", "Late Market Quarterback", "QB"),
                player("RB-HIGH", "Elite Running Back", "RB"),
                player("RB-LOW", "Replacement Running Back", "RB"),
                player("WR-HIGH", "Elite Wide Receiver", "WR"),
                player("WR-LOW", "Replacement Wide Receiver", "WR"),
                player("TE-HIGH", "Elite Tight End", "TE"),
                player("TE-LOW", "Replacement Tight End", "TE"),
                player("DST-HIGH", "Buffalo Defense", "DST"),
                player("DST-LOW", "Miami Defense", "DEF", "MIA"),
                player("K-HIGH", "Elite Kicker", "K"),
                player("K-LOW", "Replacement Kicker", "K"),
            ]
        )
        self.database.add_all(
            [
                weekly_stat(
                    player_id="QB-HIGH",
                    position="QB",
                    fantasy_points=28.0,
                    attempts=30,
                ),
                weekly_stat(
                    player_id="QB-LOW",
                    position="QB",
                    fantasy_points=14.0,
                    attempts=20,
                ),
                weekly_stat(
                    player_id="QB-LATE",
                    position="QB",
                    fantasy_points=15.0,
                    attempts=32,
                ),
                weekly_stat(
                    player_id="RB-HIGH",
                    position="RB",
                    fantasy_points=23.0,
                    carries=18,
                    targets=4,
                ),
                weekly_stat(
                    player_id="RB-LOW",
                    position="RB",
                    fantasy_points=8.0,
                    carries=9,
                    targets=1,
                ),
                weekly_stat(
                    player_id="WR-HIGH",
                    position="WR",
                    fantasy_points=22.0,
                    targets=10,
                ),
                weekly_stat(
                    player_id="WR-LOW",
                    position="WR",
                    fantasy_points=8.0,
                    targets=4,
                ),
                weekly_stat(
                    player_id="TE-HIGH",
                    position="TE",
                    fantasy_points=18.0,
                    targets=8,
                ),
                weekly_stat(
                    player_id="TE-LOW",
                    position="TE",
                    fantasy_points=6.0,
                    targets=3,
                ),
                weekly_stat(
                    player_id="DST-HIGH",
                    position="DST",
                    fantasy_points=12.0,
                ),
                weekly_stat(
                    player_id="DST-LOW",
                    position="DEF",
                    fantasy_points=4.0,
                    team_abbr="MIA",
                ),
                weekly_stat(
                    player_id="K-HIGH",
                    position="K",
                    fantasy_points=11.0,
                    kicking_fg_made=3,
                    kicking_fg_attempts=3,
                    kicking_fg_made_40_49=1,
                    kicking_fg_made_50_59=1,
                    kicking_xp_made=2,
                    kicking_xp_attempts=2,
                ),
                weekly_stat(
                    player_id="K-LOW",
                    position="K",
                    fantasy_points=5.0,
                    kicking_fg_made=1,
                    kicking_fg_attempts=2,
                    kicking_xp_made=2,
                    kicking_xp_attempts=2,
                ),
            ]
        )
        self.database.commit()

    def tearDown(self):
        self.database.close()
        Base.metadata.drop_all(bind=engine)

    def create_team(
        self,
        roster: list[tuple[str, str, bool]] | None = None,
    ) -> int:
        league = FantasyLeague(
            name="Home League",
            season=2025,
            scoring_format="ppr",
            team_count=12,
        )
        self.database.add(league)
        self.database.flush()

        fantasy_team = FantasyTeam(
            league_id=league.id,
            name="My Team",
            owner_name="Joey",
            is_user_team=True,
        )
        self.database.add(fantasy_team)
        self.database.flush()

        for player_id, roster_slot, is_starter in roster or []:
            self.database.add(
                FantasyRosterPlayer(
                    fantasy_team_id=fantasy_team.id,
                    player_id=player_id,
                    roster_slot=roster_slot,
                    is_starter=is_starter,
                )
            )

        self.database.commit()
        return fantasy_team.id

    def add_player_with_stat(
        self,
        player_id: str,
        name: str,
        position: str,
        fantasy_points: float,
    ) -> None:
        self.database.add(
            player(
                player_id,
                name,
                position,
            )
        )
        self.database.add(
            weekly_stat(
                player_id=player_id,
                position=position,
                fantasy_points=fantasy_points,
            )
        )
        self.database.commit()

    def add_2026_projection_pool(self) -> None:
        """Add a compact projection pool for 2026 PPR tests."""
        self.add_player_with_stat(
            "RB-MID",
            "Mid Projection Running Back",
            "RB",
            9.0,
        )
        self.add_player_with_stat(
            "RB-FALLBACK",
            "Fallback Running Back",
            "RB",
            16.0,
        )
        self.add_player_with_stat(
            "WR-MID",
            "Mid Projection Wide Receiver",
            "WR",
            12.0,
        )

        self.database.add_all(
            [
                projection_2026(
                    player_id="RB-HIGH",
                    position="RB",
                    projected_ppg=18.0,
                    previous_season_ppg=23.0,
                    overall_rank=8,
                    tier=1,
                    position_rank="RB3",
                    adp=9.5,
                    adp_difference=-1.5,
                ),
                projection_2026(
                    player_id="RB-MID",
                    position="RB",
                    projected_ppg=12.0,
                    previous_season_ppg=9.0,
                    overall_rank=60,
                    tier=4,
                    position_rank="RB24",
                    adp=65.0,
                ),
                projection_2026(
                    player_id="RB-LOW",
                    position="RB",
                    projected_ppg=10.0,
                    previous_season_ppg=8.0,
                    overall_rank=90,
                    tier=6,
                    position_rank="RB36",
                    adp=100.0,
                ),
                projection_2026(
                    player_id="WR-HIGH",
                    position="WR",
                    projected_ppg=15.0,
                    previous_season_ppg=22.0,
                    overall_rank=15,
                    tier=2,
                    position_rank="WR6",
                    adp=18.0,
                ),
                projection_2026(
                    player_id="WR-MID",
                    position="WR",
                    projected_ppg=14.0,
                    previous_season_ppg=12.0,
                    overall_rank=22,
                    tier=2,
                    position_rank="WR10",
                    adp=25.0,
                ),
                projection_2026(
                    player_id="WR-LOW",
                    position="WR",
                    projected_ppg=13.0,
                    previous_season_ppg=8.0,
                    overall_rank=35,
                    tier=3,
                    position_rank="WR18",
                    adp=40.0,
                ),
                projection_2026(
                    player_id="QB-HIGH",
                    position="QB",
                    projected_ppg=30.0,
                    previous_season_ppg=28.0,
                    overall_rank=20,
                    tier=1,
                    position_rank="QB1",
                    adp=22.0,
                ),
                projection_2026(
                    player_id="QB-LOW",
                    position="QB",
                    projected_ppg=17.0,
                    previous_season_ppg=14.0,
                    overall_rank=140,
                    tier=8,
                    position_rank="QB18",
                    adp=150.0,
                ),
                projection_2026(
                    player_id="QB-LATE",
                    position="QB",
                    projected_ppg=12.8,
                    previous_season_ppg=15.0,
                    overall_rank=208,
                    tier=10,
                    position_rank="QB30",
                    adp=235.3,
                ),
                projection_2026(
                    player_id="TE-HIGH",
                    position="TE",
                    projected_ppg=13.0,
                    previous_season_ppg=18.0,
                    overall_rank=40,
                    tier=2,
                    position_rank="TE4",
                    adp=42.0,
                ),
                projection_2026(
                    player_id="TE-LOW",
                    position="TE",
                    projected_ppg=8.0,
                    previous_season_ppg=6.0,
                    overall_rank=130,
                    tier=7,
                    position_rank="TE18",
                    adp=145.0,
                ),
            ]
        )
        self.database.commit()

    def add_2026_schedule_with_buf_bye(
        self,
    ) -> None:
        """Add enough 2026 schedule rows to infer a BUF bye week."""
        self.database.merge(
            team("NYJ", "New York Jets")
        )

        for week in range(1, 18):
            if week == 7:
                self.database.merge(
                    scheduled_game(
                        season=2026,
                        week=week,
                        away_team="MIA",
                        home_team="NYJ",
                    )
                )
                continue

            self.database.merge(
                scheduled_game(
                    season=2026,
                    week=week,
                    away_team="BUF",
                    home_team="MIA",
                )
            )

        self.database.commit()

    def test_empty_roster_recommendation_prefers_rb_or_wr(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )

        self.assertIn(
            response.recommended_player.position,
            {"RB", "WR"},
        )
        self.assertEqual(response.roster_counts["QB"], 0)
        self.assertTrue(
            all(
                need.current_total == 0
                for need in response.position_needs
            )
        )
        self.assertIn(
            response.recommendation_type.code,
            {
                "BEST_OVERALL_VALUE",
                "BIGGEST_TEAM_NEED",
                "POSITIONAL_SCARCITY",
                "SAFE_VALUE",
                "BALANCED_PICK",
            },
        )
        self.assertGreaterEqual(
            len(response.reason_points),
            2,
        )

    def test_2026_ppr_uses_projection_as_expected_value(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="RB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "RB-HIGH"
        )

        self.assertEqual(player.fantasy_points_per_game, 18.0)
        self.assertEqual(player.projected_ppg, 18.0)
        self.assertEqual(player.historical_ppg, 23.0)
        self.assertTrue(player.projection_available)
        self.assertEqual(player.projection_source, "2026_upload")
        self.assertEqual(player.value_source, "2026_projection")
        self.assertEqual(player.overall_rank, 8)
        self.assertEqual(player.position_rank, "RB3")
        self.assertEqual(player.tier, 1)
        self.assertEqual(player.adp, 9.5)

    def test_2025_draft_board_keeps_historical_behavior(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="RB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "RB-HIGH"
        )

        self.assertEqual(player.fantasy_points_per_game, 23.0)
        self.assertIsNone(player.projected_ppg)
        self.assertFalse(player.projection_available)
        self.assertEqual(player.value_source, "historical")

    def test_2026_missing_projection_uses_labeled_historical_fallback(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="RB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "RB-FALLBACK"
        )

        self.assertEqual(player.fantasy_points_per_game, 16.0)
        self.assertIsNone(player.projected_ppg)
        self.assertEqual(player.historical_ppg, 16.0)
        self.assertFalse(player.projection_available)
        self.assertEqual(player.value_source, "historical_fallback")

    def test_2026_vor_uses_projected_ppg_minus_projected_replacement(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="RB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "RB-HIGH"
        )

        self.assertEqual(board.replacement_levels["RB"], 10.0)
        self.assertEqual(player.value_over_replacement, 8.0)

    def test_2026_qb_projection_rank_and_adp_prevent_late_market_jump(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="QB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        ranked_ids = [
            player.player_id
            for player in board.players
        ]
        late_qb = next(
            player
            for player in board.players
            if player.player_id == "QB-LATE"
        )
        low_qb = next(
            player
            for player in board.players
            if player.player_id == "QB-LOW"
        )

        self.assertLess(
            ranked_ids.index("QB-LOW"),
            ranked_ids.index("QB-LATE"),
        )
        self.assertLess(
            late_qb.draft_score,
            low_qb.draft_score,
        )
        self.assertLess(
            late_qb.round_strategy_adjustment,
            low_qb.round_strategy_adjustment,
        )

    def test_2026_positional_scarcity_uses_projected_pool(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="WR",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "WR-HIGH"
        )

        self.assertEqual(player.fantasy_points_per_game, 15.0)
        self.assertEqual(player.positional_scarcity_bonus, 2.25)

    def test_2026_dst_does_not_receive_fake_zero_replacement_baseline(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position=None,
            limit=250,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )

        self.assertNotIn("DST", board.replacement_levels)
        self.assertNotIn(
            "DST",
            {
                player.position
                for player in board.players
            },
        )

    def test_2026_kicker_uses_existing_historical_fallback(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="K",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "K-HIGH"
        )

        self.assertEqual(player.fantasy_points_per_game, 11.0)
        self.assertIsNone(player.projected_ppg)
        self.assertFalse(player.projection_available)
        self.assertEqual(player.value_source, "historical_fallback")
        self.assertIn("K", board.replacement_levels)

    def test_2026_projection_players_include_schedule_derived_bye_week(self):
        self.add_2026_projection_pool()
        self.add_2026_schedule_with_buf_bye()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="QB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "QB-HIGH"
        )

        self.assertEqual(player.bye_week, 7)

    def test_2026_kicker_fallback_uses_2026_bye_week(self):
        self.add_2026_projection_pool()
        self.add_2026_schedule_with_buf_bye()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="K",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=16,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "K-HIGH"
        )

        self.assertEqual(player.bye_week, 7)

    def test_draft_ai_payload_separates_projection_and_historical_context(self):
        self.add_2026_projection_pool()

        board = get_draft_board(
            database=self.database,
            season=2026,
            scoring_format="ppr",
            position="RB",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        player = next(
            item
            for item in board.players
            if item.player_id == "RB-HIGH"
        )

        payload = build_compact_draft_player(player)

        self.assertEqual(payload["projection"]["projected_ppg"], 18.0)
        self.assertEqual(payload["projection"]["source"], "2026_upload")
        self.assertEqual(payload["projection"]["position_rank"], "RB3")
        self.assertEqual(payload["historical"]["historical_ppg"], 23.0)
        self.assertEqual(
            payload["historical"]["previous_season_ppg"],
            23.0,
        )

    def test_2026_draft_board_batch_loads_projection_rows(self):
        self.add_2026_projection_pool()
        projection_query_count = 0

        def count_projection_queries(
            conn,
            cursor,
            statement,
            parameters,
            context,
            executemany,
        ):
            nonlocal projection_query_count
            if "player_projections_2026" in statement:
                projection_query_count += 1

        event.listen(
            engine,
            "before_cursor_execute",
            count_projection_queries,
        )
        try:
            get_draft_board(
                database=self.database,
                season=2026,
                scoring_format="ppr",
                position=None,
                limit=250,
                drafted_player_ids=None,
                team_id=None,
                round=1,
            )
        finally:
            event.remove(
                engine,
                "before_cursor_execute",
                count_projection_queries,
            )

        self.assertLessEqual(projection_query_count, 3)

    def test_draft_ai_endpoint_rejects_non_user_turn(self):
        with self.assertRaises(HTTPException) as error:
            analyze_draft(
                payload=AIDraftAnalysisRequest(
                    league_id=1,
                    is_user_turn=False,
                    season=2025,
                    week=1,
                    scoring_format="ppr",
                    candidate_player_ids=[
                        "RB-HIGH",
                    ],
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 409)
        self.assertIn(
            "only runs when it is your pick",
            error.exception.detail,
        )

    def test_recommendation_ai_pauses_on_non_user_turn(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                include_ai=True,
                is_user_turn=False,
            ),
            database=self.database,
        )

        self.assertIsNone(response.ai_analysis)
        self.assertEqual(response.ai_status, "not_user_turn")

    def test_valid_ai_disagreement_changes_final_draft_player(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )
        override_player = response.alternatives[0]

        apply_draft_ai_final_decision(
            recommendation=response,
            ai_analysis=build_ai_response(
                agreement="disagree",
                confidence=0.8,
                recommended_player_id=override_player.player_id,
            ),
        )

        self.assertEqual(response.recommendation_source, "ai_override")
        self.assertEqual(
            response.final_recommended_player.player_id,
            override_player.player_id,
        )

    def test_low_confidence_ai_disagreement_keeps_algorithm_pick(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )
        algorithm_player_id = response.recommended_player.player_id

        apply_draft_ai_final_decision(
            recommendation=response,
            ai_analysis=build_ai_response(
                agreement="disagree",
                confidence=0.64,
                recommended_player_id=response.alternatives[0].player_id,
            ),
        )

        self.assertEqual(response.recommendation_source, "algorithm")
        self.assertEqual(
            response.final_recommended_player.player_id,
            algorithm_player_id,
        )

    def test_invalid_ai_candidate_keeps_algorithm_pick(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )
        algorithm_player_id = response.recommended_player.player_id

        apply_draft_ai_final_decision(
            recommendation=response,
            ai_analysis=build_ai_response(
                agreement="disagree",
                confidence=0.9,
                recommended_player_id="NOT-A-CANDIDATE",
            ),
        )

        self.assertEqual(response.recommendation_source, "algorithm")
        self.assertEqual(
            response.final_recommended_player.player_id,
            algorithm_player_id,
        )

    def test_trade_ai_action_override_requires_valid_disagreement(self):
        valid_action = resolve_trade_override_action(
            build_ai_response(
                agreement="disagree",
                confidence=0.8,
                trade_action="reject",
            )
        )
        low_confidence_action = resolve_trade_override_action(
            build_ai_response(
                agreement="disagree",
                confidence=0.5,
                trade_action="reject",
            )
        )
        agreeing_action = resolve_trade_override_action(
            build_ai_response(
                agreement="agree",
                confidence=0.9,
                trade_action="reject",
            )
        )

        self.assertEqual(valid_action, "reject")
        self.assertIsNone(low_confidence_action)
        self.assertIsNone(agreeing_action)

    def test_explainability_score_components_match_final_score(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )
        breakdown = response.score_breakdown
        expected_score = round(
            max(
                breakdown.player_value
                + breakdown.roster_need_bonus
                + breakdown.positional_scarcity_bonus
                + breakdown.round_strategy_adjustment
                - breakdown.positional_overload_penalty,
                0.0,
            ),
            2,
        )

        self.assertEqual(
            expected_score,
            breakdown.final_draft_score,
        )
        self.assertEqual(
            breakdown.final_draft_score,
            response.recommended_player.draft_score,
        )

    def test_explainability_uses_true_second_ranked_player(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )

        self.assertGreaterEqual(
            len(response.alternatives),
            1,
        )
        self.assertEqual(
            response.next_best_comparison.alternative_player_name,
            response.alternatives[0].display_name,
        )
        self.assertEqual(
            response.next_best_comparison.alternative_final_score,
            response.alternatives[0].draft_score,
        )

    def test_explainability_reason_points_are_supported(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(),
            database=self.database,
        )
        supported_phrases = (
            "biggest roster need",
            "open starter slot",
            "highest raw player value",
            "highest value over replacement",
            "tier drops",
            "overload penalty",
            "early-round strategy penalty",
            "filling starters before rounds run out",
            "draft score",
            "balanced mix",
            "Estimated points based on selected historical-season production",
        )

        for reason in response.reason_points:
            self.assertTrue(
                any(
                    phrase in reason
                    for phrase in supported_phrases
                ),
                reason,
            )

    def test_partially_filled_roster_changes_position_need(self):
        team_id = self.create_team(
            [("RB-HIGH", "RB-1", True)]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=["RB-HIGH"],
            ),
            database=self.database,
        )
        rb_need = next(
            need
            for need in response.position_needs
            if need.position == "RB"
        )

        self.assertEqual(response.roster_counts["RB"], 1)
        self.assertEqual(rb_need.current_starters, 1)
        self.assertEqual(rb_need.open_starter_slots, 1)

    def test_empty_te_starter_slot_is_prioritized_over_extra_depth(self):
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "QB-HIGH",
                    "RB-HIGH",
                    "RB-LOW",
                    "WR-HIGH",
                    "WR-LOW",
                ],
                round=5,
            ),
            database=self.database,
        )

        self.assertEqual(
            response.recommended_player.player_id,
            "TE-HIGH",
        )
        te_need = next(
            need
            for need in response.position_needs
            if need.position == "TE"
        )
        self.assertEqual(te_need.open_starter_slots, 1)

    def test_final_round_forces_open_starter_over_high_value_depth(self):
        self.add_player_with_stat(
            "RB-SUPER",
            "Flex Running Back",
            "RB",
            18.0,
        )
        self.add_player_with_stat(
            "RB-BENCH",
            "High Value Bench Running Back",
            "RB",
            35.0,
        )
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
                ("RB-SUPER", "FLEX-1", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "QB-HIGH",
                    "RB-HIGH",
                    "RB-LOW",
                    "WR-HIGH",
                    "WR-LOW",
                    "RB-SUPER",
                ],
                round=3,
                round_count=3,
            ),
            database=self.database,
        )

        self.assertEqual(
            response.recommended_player.player_id,
            "TE-HIGH",
        )
        self.assertGreaterEqual(
            response.recommended_player.round_strategy_adjustment,
            20,
        )

    def test_wr_heavy_roster_explanation_can_surface_other_needs(self):
        team_id = self.create_team(
            [
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "WR-HIGH",
                    "WR-LOW",
                ],
                round=3,
            ),
            database=self.database,
        )

        self.assertNotEqual(
            response.team_context.biggest_need,
            "WR",
        )
        self.assertIn(
            response.team_context.biggest_need,
            {
                "QB",
                "RB",
                "TE",
                "DST",
            },
        )

    def test_rb_heavy_roster_explanation_can_surface_other_needs(self):
        team_id = self.create_team(
            [
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "RB-HIGH",
                    "RB-LOW",
                ],
                round=3,
            ),
            database=self.database,
        )

        self.assertNotEqual(
            response.team_context.biggest_need,
            "RB",
        )
        self.assertIn(
            response.team_context.biggest_need,
            {
                "QB",
                "WR",
                "TE",
                "DST",
            },
        )

    def test_full_qb_slot_reduces_qb_need(self):
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("QB-LOW", "BENCH-1", False),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=["QB-HIGH"],
            ),
            database=self.database,
        )
        qb_need = next(
            need
            for need in response.position_needs
            if need.position == "QB"
        )

        self.assertEqual(response.roster_counts["QB"], 2)
        self.assertEqual(qb_need.open_starter_slots, 0)
        self.assertEqual(qb_need.need_score, 0)

    def test_second_defense_is_hard_suppressed(self):
        team_id = self.create_team(
            [
                ("DST-HIGH", "DST-1", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=["DST-HIGH"],
                round=16,
            ),
            database=self.database,
        )

        self.assertNotEqual(
            response.recommended_player.position,
            "DST",
        )
        with self.assertRaises(HTTPException) as error:
            get_draft_board(
                database=self.database,
                season=2025,
                scoring_format="ppr",
                position="DST",
                limit=10,
                drafted_player_ids=["DST-HIGH"],
                team_id=team_id,
                round=16,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertIn(
            "No eligible players remain",
            error.exception.detail,
        )

    def test_second_kicker_is_hard_suppressed(self):
        team_id = self.create_team(
            [
                ("K-HIGH", "K-1", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=["K-HIGH"],
                round=16,
            ),
            database=self.database,
        )

        self.assertNotEqual(
            response.recommended_player.position,
            "K",
        )
        with self.assertRaises(HTTPException) as error:
            get_draft_board(
                database=self.database,
                season=2025,
                scoring_format="ppr",
                position="K",
                limit=10,
                drafted_player_ids=["K-HIGH"],
                team_id=team_id,
                round=16,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertIn(
            "No eligible players remain",
            error.exception.detail,
        )

    def test_third_quarterback_is_strongly_suppressed(self):
        self.database.add(
            player(
                "QB-THIRD",
                "Third Quarterback",
                "QB",
            )
        )
        self.database.add(
            weekly_stat(
                player_id="QB-THIRD",
                position="QB",
                fantasy_points=13.0,
                attempts=18,
            )
        )
        self.database.commit()
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("QB-LOW", "BENCH-1", False),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "QB-HIGH",
                    "QB-LOW",
                ],
                round=16,
            ),
            database=self.database,
        )
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="QB",
            limit=10,
            drafted_player_ids=[
                "QB-HIGH",
                "QB-LOW",
            ],
            team_id=team_id,
            round=16,
        )

        self.assertNotEqual(
            response.recommended_player.position,
            "QB",
        )
        self.assertGreaterEqual(
            board.players[0].positional_overload_penalty,
            100,
        )
        self.assertEqual(board.players[0].draft_score, 0)

    def test_drafted_player_exclusion(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                drafted_player_ids=["RB-HIGH"],
            ),
            database=self.database,
        )

        self.assertNotEqual(
            response.recommended_player.player_id,
            "RB-HIGH",
        )
        self.assertNotIn(
            "RB-HIGH",
            [
                player.player_id
                for player in response.best_available
            ],
        )

    def test_early_round_qb_penalty(self):
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="QB",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )

        self.assertLess(
            board.players[0].round_strategy_adjustment,
            0,
        )

    def test_early_round_dst_suppression(self):
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                round=1,
            ),
            database=self.database,
        )
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="DST",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )

        self.assertNotEqual(
            response.recommended_player.position,
            "DST",
        )
        self.assertEqual(board.players[0].draft_score, 0)

    def test_dst_stays_suppressed_without_core_depth_even_late(self):
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="DST",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=16,
        )

        self.assertEqual(board.players[0].draft_score, 0)
        self.assertGreater(
            board.players[0].positional_overload_penalty,
            100,
        )
        self.assertIn(
            "TEAM-DEF-BUF",
            [
                player.player_id
                for player in board.players
            ],
        )

    def test_kicker_stays_suppressed_without_core_depth(self):
        early_board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="K",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=1,
        )
        late_board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="K",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=16,
        )

        self.assertEqual(
            early_board.players[0].position,
            "K",
        )
        self.assertEqual(
            early_board.players[0].draft_score,
            0,
        )
        self.assertEqual(
            late_board.players[0].position,
            "K",
        )
        self.assertEqual(
            late_board.players[0].draft_score,
            0,
        )
        self.assertGreater(
            late_board.players[0].positional_overload_penalty,
            100,
        )

    def test_kicker_board_uses_kicking_points_and_distance_data(self):
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="K",
            limit=10,
            drafted_player_ids=None,
            team_id=None,
            round=16,
        )

        self.assertEqual(
            board.players[0].player_id,
            "K-HIGH",
        )
        self.assertEqual(
            board.players[0].fantasy_points_per_game,
            11.0,
        )
        self.assertGreater(
            board.players[0].workload_bonus,
            board.players[1].workload_bonus,
        )

    def test_late_round_recommendation_does_not_force_specialist_without_depth(self):
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
                ("TE-HIGH", "TE-1", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "QB-HIGH",
                    "RB-HIGH",
                    "RB-LOW",
                    "WR-HIGH",
                    "WR-LOW",
                    "TE-HIGH",
                ],
                round=16,
            ),
            database=self.database,
        )

        self.assertNotIn(
            response.recommended_player.position,
            {
                "DST",
                "K",
            },
        )
        self.assertIn(
            response.recommended_player.position,
            {
                "QB",
                "RB",
                "WR",
                "TE",
            },
        )

    def test_recommendation_allows_specialist_after_core_depth_is_ready(self):
        self.add_player_with_stat(
            "RB-DEPTH-1",
            "Depth Running Back 1",
            "RB",
            7.0,
        )
        self.add_player_with_stat(
            "RB-DEPTH-2",
            "Depth Running Back 2",
            "RB",
            6.0,
        )
        self.add_player_with_stat(
            "WR-DEPTH-1",
            "Depth Wide Receiver 1",
            "WR",
            7.0,
        )
        self.add_player_with_stat(
            "WR-DEPTH-2",
            "Depth Wide Receiver 2",
            "WR",
            6.0,
        )
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("QB-LOW", "BENCH-1", False),
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
                ("RB-DEPTH-1", "BENCH-2", False),
                ("RB-DEPTH-2", "BENCH-3", False),
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
                ("WR-DEPTH-1", "BENCH-4", False),
                ("WR-DEPTH-2", "BENCH-5", False),
                ("TE-HIGH", "TE-1", True),
                ("TE-LOW", "BENCH-6", False),
            ]
        )

        drafted_player_ids = [
            "QB-HIGH",
            "QB-LOW",
            "RB-HIGH",
            "RB-LOW",
            "RB-DEPTH-1",
            "RB-DEPTH-2",
            "WR-HIGH",
            "WR-LOW",
            "WR-DEPTH-1",
            "WR-DEPTH-2",
            "TE-HIGH",
            "TE-LOW",
        ]
        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=drafted_player_ids,
                round=8,
            ),
            database=self.database,
        )
        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="DST",
            limit=10,
            drafted_player_ids=drafted_player_ids,
            team_id=team_id,
            round=8,
        )

        self.assertIn(
            response.recommended_player.position,
            {
                "DST",
                "K",
            },
        )
        self.assertGreater(
            board.players[0].draft_score,
            0,
        )
        self.assertEqual(
            board.players[0].positional_overload_penalty,
            0,
        )

    def test_late_round_recommendation_fills_kicker_when_defense_is_set(self):
        self.add_player_with_stat(
            "RB-DEPTH-1",
            "Depth Running Back 1",
            "RB",
            7.0,
        )
        self.add_player_with_stat(
            "RB-DEPTH-2",
            "Depth Running Back 2",
            "RB",
            6.0,
        )
        self.add_player_with_stat(
            "WR-DEPTH-1",
            "Depth Wide Receiver 1",
            "WR",
            7.0,
        )
        self.add_player_with_stat(
            "WR-DEPTH-2",
            "Depth Wide Receiver 2",
            "WR",
            6.0,
        )
        team_id = self.create_team(
            [
                ("QB-HIGH", "QB-1", True),
                ("QB-LOW", "BENCH-1", False),
                ("RB-HIGH", "RB-1", True),
                ("RB-LOW", "RB-2", True),
                ("RB-DEPTH-1", "BENCH-2", False),
                ("RB-DEPTH-2", "BENCH-3", False),
                ("WR-HIGH", "WR-1", True),
                ("WR-LOW", "WR-2", True),
                ("WR-DEPTH-1", "BENCH-4", False),
                ("WR-DEPTH-2", "BENCH-5", False),
                ("TE-HIGH", "TE-1", True),
                ("TE-LOW", "BENCH-6", False),
                ("DST-HIGH", "DST-1", True),
            ]
        )

        response = recommend_draft_pick(
            payload=DraftRecommendationRequest(
                team_id=team_id,
                drafted_player_ids=[
                    "QB-HIGH",
                    "RB-HIGH",
                    "RB-LOW",
                    "WR-HIGH",
                    "WR-LOW",
                    "TE-HIGH",
                    "DST-HIGH",
                    "QB-LOW",
                    "RB-DEPTH-1",
                    "RB-DEPTH-2",
                    "WR-DEPTH-1",
                    "WR-DEPTH-2",
                    "TE-LOW",
                ],
                round=8,
            ),
            database=self.database,
        )

        self.assertEqual(
            response.recommended_player.position,
            "K",
        )
        self.assertNotEqual(
            response.recommended_player.player_id,
            "QB-LOW",
        )

    def test_synthetic_defenses_are_ranked_by_historical_points_allowed(self):
        self.database.add(
            player(
                "MIA-QB",
                "Miami Quarterback",
                "QB",
                "MIA",
            )
        )
        self.database.add(
            weekly_stat(
                player_id="MIA-QB",
                position="QB",
                fantasy_points=4.0,
                team_abbr="MIA",
                opponent_team="BUF",
            )
        )
        self.database.commit()

        board = get_draft_board(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            position="DST",
            limit=20,
            drafted_player_ids=None,
            team_id=None,
            round=16,
        )
        player_ids = [
            player.player_id
            for player in board.players
        ]

        self.assertLess(
            player_ids.index("TEAM-DEF-BUF"),
            player_ids.index("TEAM-DEF-MIA"),
        )

    def test_invalid_team_id_returns_404(self):
        with self.assertRaises(HTTPException) as error:
            recommend_draft_pick(
                payload=DraftRecommendationRequest(
                    team_id=999,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 404)

    def test_missing_season_data_returns_400(self):
        with self.assertRaises(HTTPException) as error:
            recommend_draft_pick(
                payload=DraftRecommendationRequest(
                    season=2027,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertIn(
            "usable season statistics",
            error.exception.detail,
        )

    def test_no_available_players_returns_400(self):
        with self.assertRaises(HTTPException) as error:
            recommend_draft_pick(
                payload=DraftRecommendationRequest(
                    drafted_player_ids=[
                        "QB-HIGH",
                        "QB-LOW",
                        "QB-LATE",
                        "RB-HIGH",
                        "RB-LOW",
                        "WR-HIGH",
                        "WR-LOW",
                        "TE-HIGH",
                        "TE-LOW",
                        "DST-HIGH",
                        "DST-LOW",
                        "TEAM-DEF-BUF",
                        "TEAM-DEF-MIA",
                        "K-HIGH",
                        "K-LOW",
                    ],
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertIn(
            "No eligible players remain",
            error.exception.detail,
        )

    def test_create_session_loads_pick_state_and_recommendation(self):
        response = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=3,
                draft_position=2,
            ),
            database=self.database,
        )

        self.assertEqual(response.pick_state.current_round, 1)
        self.assertEqual(response.pick_state.overall_pick, 1)
        self.assertEqual(response.pick_state.team_currently_selecting, 1)
        self.assertEqual(response.pick_state.user_next_pick, 2)
        self.assertEqual(response.pick_state.selections_until_user_turn, 1)
        self.assertIsNotNone(response.recommendation)
        self.assertIsNone(response.session.league_id)
        self.assertIsNone(response.session.fantasy_team_id)

    def test_record_other_pick_advances_snake_draft(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=3,
                draft_position=4,
            ),
            database=self.database,
        )

        response = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="RB-HIGH",
                is_user_pick=False,
            ),
            database=self.database,
        )

        self.assertEqual(response.pick_state.overall_pick, 2)
        self.assertEqual(response.pick_state.team_currently_selecting, 2)
        self.assertEqual(response.pick_state.user_next_pick, 4)
        self.assertNotIn("RB-HIGH", response.drafted_player_ids[1:])

    def test_user_pick_syncs_to_fantasy_roster_and_updates_needs(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=3,
                draft_position=1,
            ),
            database=self.database,
        )

        response = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="RB-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )

        roster_player = self.database.query(
            FantasyRosterPlayer
        ).filter_by(
            fantasy_team_id=response.session.fantasy_team_id,
            player_id="RB-HIGH",
        ).one_or_none()
        rb_need = next(
            need
            for need in response.user_roster.position_needs
            if need.position == "RB"
        )

        drafted_slot = next(
            slot
            for slot in response.user_roster.slots
            if slot.player
            and slot.player.player_id == "RB-HIGH"
        )

        self.assertIsNone(roster_player)
        self.assertEqual(drafted_slot.roster_slot, "RB-1")
        self.assertEqual(response.user_roster.starter_slots_filled, 1)
        self.assertGreater(response.user_roster.total_estimated_ppr, 0)
        self.assertEqual(rb_need.current_total, 1)

    def test_user_can_draft_defense_to_dst_slot(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )

        response = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="DST-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )

        roster_player = self.database.query(
            FantasyRosterPlayer
        ).filter_by(
            fantasy_team_id=response.session.fantasy_team_id,
            player_id="DST-HIGH",
        ).one_or_none()

        drafted_slot = next(
            slot
            for slot in response.user_roster.slots
            if slot.player
            and slot.player.player_id == "DST-HIGH"
        )

        self.assertIsNone(roster_player)
        self.assertEqual(drafted_slot.roster_slot, "DST-1")

    def test_user_can_draft_synthetic_team_defense(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )

        response = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="TEAM-DEF-BUF",
                is_user_pick=True,
            ),
            database=self.database,
        )

        roster_player = self.database.query(
            FantasyRosterPlayer
        ).filter_by(
            fantasy_team_id=response.session.fantasy_team_id,
            player_id="TEAM-DEF-BUF",
        ).one_or_none()
        player = self.database.get(
            Player,
            "TEAM-DEF-BUF",
        )

        self.assertIsNotNone(player)
        drafted_slot = next(
            slot
            for slot in response.user_roster.slots
            if slot.player
            and slot.player.player_id == "TEAM-DEF-BUF"
        )

        self.assertIsNone(roster_player)
        self.assertEqual(drafted_slot.roster_slot, "DST-1")

    def test_user_cannot_draft_second_defense(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )
        picked = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="DST-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )
        draft_session = self.database.get(
            DraftSession,
            picked.session.id,
        )
        draft_session.current_overall_pick = 5
        self.database.commit()

        with self.assertRaises(HTTPException) as error:
            record_pick(
                draft_session_id=picked.session.id,
                payload=DraftPickCreate(
                    player_id="TEAM-DEF-BUF",
                    is_user_pick=True,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_user_can_draft_kicker_to_k_slot(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )

        response = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="K-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )

        roster_player = self.database.query(
            FantasyRosterPlayer
        ).filter_by(
            fantasy_team_id=response.session.fantasy_team_id,
            player_id="K-HIGH",
        ).one_or_none()

        drafted_slot = next(
            slot
            for slot in response.user_roster.slots
            if slot.player
            and slot.player.player_id == "K-HIGH"
        )

        self.assertIsNone(roster_player)
        self.assertEqual(drafted_slot.roster_slot, "K-1")

    def test_user_cannot_draft_second_kicker(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )
        picked = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="K-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )
        draft_session = self.database.get(
            DraftSession,
            picked.session.id,
        )
        draft_session.current_overall_pick = 5
        self.database.commit()

        with self.assertRaises(HTTPException) as error:
            record_pick(
                draft_session_id=picked.session.id,
                payload=DraftPickCreate(
                    player_id="K-LOW",
                    is_user_pick=True,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_other_draft_team_cannot_record_second_kicker(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=16,
                draft_position=1,
            ),
            database=self.database,
        )
        draft_session = self.database.get(
            DraftSession,
            created.session.id,
        )
        draft_session.current_overall_pick = 2
        self.database.commit()

        record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="K-HIGH",
                is_user_pick=False,
            ),
            database=self.database,
        )
        draft_session = self.database.get(
            DraftSession,
            created.session.id,
        )
        draft_session.current_overall_pick = 7
        self.database.commit()

        with self.assertRaises(HTTPException) as error:
            record_pick(
                draft_session_id=created.session.id,
                payload=DraftPickCreate(
                    player_id="K-LOW",
                    is_user_pick=False,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_undo_latest_user_pick_removes_synced_roster_player(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=3,
                draft_position=1,
            ),
            database=self.database,
        )
        picked = record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="RB-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )

        response = undo_latest_pick(
            draft_session_id=picked.session.id,
            database=self.database,
        )

        roster_player = self.database.query(
            FantasyRosterPlayer
        ).filter_by(
            fantasy_team_id=response.session.fantasy_team_id,
            player_id="RB-HIGH",
        ).one_or_none()

        self.assertIsNone(roster_player)
        self.assertEqual(response.pick_state.overall_pick, 1)
        self.assertEqual(response.drafted_player_ids, [])

    def test_continue_session_reloads_history_and_availability(self):
        created = create_session(
            payload=DraftSessionCreate(
                league_name="Draft League",
                user_team_name="My Draft Team",
                team_count=4,
                round_count=3,
                draft_position=1,
            ),
            database=self.database,
        )
        record_pick(
            draft_session_id=created.session.id,
            payload=DraftPickCreate(
                player_id="RB-HIGH",
                is_user_pick=True,
            ),
            database=self.database,
        )

        response = get_session(
            draft_session_id=created.session.id,
            database=self.database,
        )

        self.assertEqual(len(response.picks), 1)
        self.assertEqual(response.picks[0].player_id, "RB-HIGH")
        self.assertNotIn(
            "RB-HIGH",
            [
                player.player_id
                for player in response.board.players
            ],
        )


if __name__ == "__main__":
    unittest.main()
