"""Tests for the native Fantasy IQ league scoring engine."""

import os
import unittest

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401
from app.database import Base
from models.fantasy_league import FantasyLeague
from models.game import Game
from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat
from services.fantasy_scoring import (
    calculate_player_fantasy_points,
    score_player_for_week,
    score_players_for_week,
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


def league(
    *,
    reception_points: float = 1.0,
    passing_yards_per_point: float = 25.0,
    rushing_yards_per_point: float = 10.0,
    receiving_yards_per_point: float = 10.0,
) -> FantasyLeague:
    """Build a deterministic test league."""
    return FantasyLeague(
        id=1,
        name="Native Scoring League",
        season=2026,
        provider="manual",
        scoring_format="ppr",
        reception_points=reception_points,
        passing_yards_per_point=passing_yards_per_point,
        passing_td_points=4.0,
        interception_points=-2.0,
        rushing_yards_per_point=rushing_yards_per_point,
        rushing_td_points=6.0,
        receiving_yards_per_point=receiving_yards_per_point,
        receiving_td_points=6.0,
        team_count=10,
    )


def weekly_stat(
    *,
    player_id: str = "00-QB1",
    position: str = "QB",
    weekly_stat_id: int = 1,
    passing_yards: float = 0.0,
    passing_tds: int = 0,
    passing_interceptions: int = 0,
    rushing_yards: float = 0.0,
    rushing_tds: int = 0,
    receptions: int = 0,
    receiving_yards: float = 0.0,
    receiving_tds: int = 0,
    kicking_fg_made: int = 0,
    kicking_fg_missed: int = 0,
    kicking_fg_made_40_49: int = 0,
    kicking_fg_made_50_59: int = 0,
    kicking_fg_made_60_plus: int = 0,
    kicking_xp_made: int = 0,
    kicking_xp_missed: int = 0,
    fantasy_points: float | None = None,
    fantasy_points_ppr: float | None = None,
) -> WeeklyFantasyStat:
    """Build one weekly stat row with only scoring fields populated."""
    return WeeklyFantasyStat(
        weekly_stat_id=weekly_stat_id,
        player_id=player_id,
        game_id="2026_01_BUF_KC",
        season=2026,
        week=1,
        season_type="REG",
        team="BUF",
        opponent_team="KC",
        position=position,
        passing_yards=passing_yards,
        passing_tds=passing_tds,
        passing_interceptions=passing_interceptions,
        rushing_yards=rushing_yards,
        rushing_tds=rushing_tds,
        receptions=receptions,
        receiving_yards=receiving_yards,
        receiving_tds=receiving_tds,
        kicking_fg_made=kicking_fg_made,
        kicking_fg_missed=kicking_fg_missed,
        kicking_fg_made_40_49=kicking_fg_made_40_49,
        kicking_fg_made_50_59=kicking_fg_made_50_59,
        kicking_fg_made_60_plus=kicking_fg_made_60_plus,
        kicking_xp_made=kicking_xp_made,
        kicking_xp_missed=kicking_xp_missed,
        fantasy_points=fantasy_points,
        fantasy_points_ppr=fantasy_points_ppr,
    )


class FantasyScoringServiceTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        self.database = TestingSessionLocal()

    def tearDown(self):
        self.database.close()
        Base.metadata.drop_all(bind=engine)

    def seed_database(self) -> FantasyLeague:
        test_league = league()
        self.database.add_all(
            [
                Team(team_abbr="BUF", team_name="Buffalo Bills"),
                Team(team_abbr="KC", team_name="Kansas City Chiefs"),
                Player(
                    gsis_id="00-QB1",
                    display_name="Test QB",
                    position="QB",
                    latest_team="BUF",
                ),
                Player(
                    gsis_id="00-RB1",
                    display_name="Test RB",
                    position="RB",
                    latest_team="BUF",
                ),
                Game(
                    game_id="2026_01_BUF_KC",
                    season=2026,
                    game_type="REG",
                    week=1,
                    away_team="BUF",
                    home_team="KC",
                ),
                test_league,
            ]
        )
        self.database.commit()
        return test_league

    def test_qb_passing_only_score(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                passing_yards=250,
                passing_tds=2,
                passing_interceptions=1,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.total_points, 16.0)
        self.assertEqual(score.breakdown.passing.points, 16.0)
        self.assertEqual(
            score.breakdown.passing.components["passing_yards"],
            10.0,
        )
        self.assertEqual(
            score.breakdown.passing.components["passing_tds"],
            8.0,
        )
        self.assertEqual(
            score.breakdown.passing.components["passing_interceptions"],
            -2.0,
        )

    def test_qb_passing_and_rushing_score(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                passing_yards=250,
                passing_tds=2,
                passing_interceptions=1,
                rushing_yards=40,
                rushing_tds=1,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.breakdown.passing.points, 16.0)
        self.assertEqual(score.breakdown.rushing.points, 10.0)
        self.assertEqual(score.total_points, 26.0)

    def test_rb_rushing_and_receiving_score(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-RB1",
                position="RB",
                rushing_yards=80,
                rushing_tds=1,
                receptions=5,
                receiving_yards=40,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.breakdown.rushing.points, 14.0)
        self.assertEqual(score.breakdown.receiving.points, 9.0)
        self.assertEqual(score.total_points, 23.0)

    def test_wr_receiving_score(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-WR1",
                position="WR",
                receptions=7,
                receiving_yards=120,
                receiving_tds=1,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.total_points, 25.0)

    def test_te_ppr_receptions(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-TE1",
                position="TE",
                receptions=10,
                receiving_yards=50,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.total_points, 15.0)

    def test_standard_scoring_uses_zero_reception_points(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-WR1",
                position="WR",
                receptions=5,
                receiving_yards=50,
            ),
            league_settings=league(reception_points=0.0),
        )

        self.assertEqual(score.total_points, 5.0)

    def test_half_ppr_uses_explicit_reception_points(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-WR1",
                position="WR",
                receptions=5,
                receiving_yards=50,
            ),
            league_settings=league(reception_points=0.5),
        )

        self.assertEqual(score.total_points, 7.5)

    def test_full_ppr_uses_explicit_reception_points(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-WR1",
                position="WR",
                receptions=5,
                receiving_yards=50,
            ),
            league_settings=league(reception_points=1.0),
        )

        self.assertEqual(score.total_points, 10.0)

    def test_negative_interceptions_are_applied(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                passing_interceptions=3,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.total_points, -6.0)

    def test_player_with_zero_stats_scores_zero(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(),
            league_settings=league(),
        )

        self.assertTrue(score.stat_available)
        self.assertEqual(score.total_points, 0.0)

    def test_player_with_no_weekly_stat_scores_zero_without_crashing(self):
        test_league = self.seed_database()

        score = score_player_for_week(
            database=self.database,
            league_id=test_league.id,
            player_id="00-QB1",
            season=2026,
            week=1,
        )

        self.assertFalse(score.stat_available)
        self.assertEqual(score.total_points, 0.0)
        self.assertIn("No WeeklyFantasyStat", score.warnings[0])

    def test_invalid_yards_per_point_setting_raises_clear_error(self):
        with self.assertRaisesRegex(
            ValueError,
            "passing_yards_per_point",
        ):
            calculate_player_fantasy_points(
                weekly_stat=weekly_stat(passing_yards=100),
                league_settings=league(passing_yards_per_point=0.0),
            )

    def test_batch_player_scoring(self):
        test_league = self.seed_database()
        self.database.add_all(
            [
                weekly_stat(
                    weekly_stat_id=None,
                    player_id="00-QB1",
                    position="QB",
                    passing_yards=250,
                    passing_tds=2,
                    passing_interceptions=1,
                ),
                weekly_stat(
                    weekly_stat_id=None,
                    player_id="00-RB1",
                    position="RB",
                    rushing_yards=80,
                    rushing_tds=1,
                    receptions=5,
                    receiving_yards=40,
                ),
            ]
        )
        self.database.commit()

        scores = score_players_for_week(
            database=self.database,
            league=test_league,
            player_ids=["00-QB1", "00-RB1", "00-MISSING"],
            season=2026,
            week=1,
        )

        self.assertEqual(scores["00-QB1"].total_points, 16.0)
        self.assertEqual(scores["00-RB1"].total_points, 23.0)
        self.assertEqual(scores["00-MISSING"].total_points, 0.0)
        self.assertFalse(scores["00-MISSING"].stat_available)

    def test_kicker_scoring_preserves_existing_common_behavior(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="00-K1",
                position="K",
                kicking_fg_made=3,
                kicking_fg_made_40_49=1,
                kicking_fg_made_50_59=1,
                kicking_xp_made=2,
            ),
            league_settings=league(),
        )

        self.assertEqual(score.breakdown.kicking.points, 14.0)
        self.assertEqual(score.total_points, 14.0)

    def test_dst_scoring_is_explicitly_unsupported(self):
        score = calculate_player_fantasy_points(
            weekly_stat=weekly_stat(
                player_id="TEAM-DEF-BUF",
                position="DST",
            ),
            league_settings=league(),
        )

        self.assertEqual(score.total_points, 0.0)
        self.assertFalse(score.breakdown.dst.supported)
        self.assertIn("Native DST scoring is not supported", score.warnings[0])

    def test_native_ppr_matches_stored_ppr_for_supported_offensive_stats(self):
        stat_lines = [
            weekly_stat(
                player_id="00-QB1",
                position="QB",
                passing_yards=300,
                passing_tds=3,
                passing_interceptions=1,
                rushing_yards=20,
                fantasy_points_ppr=24.0,
            ),
            weekly_stat(
                player_id="00-RB1",
                position="RB",
                rushing_yards=90,
                rushing_tds=1,
                receptions=4,
                receiving_yards=30,
                fantasy_points_ppr=22.0,
            ),
            weekly_stat(
                player_id="00-WR1",
                position="WR",
                receptions=8,
                receiving_yards=110,
                receiving_tds=1,
                fantasy_points_ppr=25.0,
            ),
            weekly_stat(
                player_id="00-TE1",
                position="TE",
                receptions=5,
                receiving_yards=55,
                fantasy_points_ppr=10.5,
            ),
        ]

        for stat_line in stat_lines:
            with self.subTest(player_id=stat_line.player_id):
                score = calculate_player_fantasy_points(
                    weekly_stat=stat_line,
                    league_settings=league(),
                )

                self.assertEqual(
                    score.total_points,
                    score.stored_fantasy_points_ppr,
                )


if __name__ == "__main__":
    unittest.main()
