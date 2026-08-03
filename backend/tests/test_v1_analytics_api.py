"""Tests for Version 1 fantasy analytics API routes."""

import os
import unittest

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes.leaders import (
    get_fantasy_leaders,
    get_passing_leaders,
    get_receiving_leaders,
    get_rushing_leaders,
    get_weekly_leaders,
)
from api.routes.players import (
    compare_players,
    get_player,
    get_player_season_summary,
    list_players,
)
from api.routes.teams import get_team_fantasy_summary
from api.routes.weekly_stats import get_player_weekly_stats
from app.database import Base
from models.game import Game
from models.player import Player
from models.team import Team
from models.weekly_fantasy_stat import WeeklyFantasyStat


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
    """Build a required team row."""
    return Team(
        team_abbr=abbr,
        team_name=name,
    )


def player(
    gsis_id: str,
    name: str,
    position: str,
    latest_team: str,
) -> Player:
    """Build a required player row."""
    return Player(
        gsis_id=gsis_id,
        display_name=name,
        position=position,
        latest_team=latest_team,
    )


def game(game_id: str, week: int, away: str = "BUF", home: str = "MIA") -> Game:
    """Build a required game row."""
    return Game(
        game_id=game_id,
        season=2025,
        game_type="REG",
        week=week,
        away_team=away,
        home_team=home,
    )


def weekly_stat(**overrides) -> WeeklyFantasyStat:
    """Build a weekly stat row with fantasy-relevant defaults."""
    row = {
        "player_id": "00-QB1",
        "game_id": "2025_01_BUF_MIA",
        "season": 2025,
        "week": 1,
        "season_type": "REG",
        "team": "BUF",
        "opponent_team": "MIA",
        "position": "QB",
        "attempts": 30,
        "completions": 20,
        "passing_yards": 250,
        "passing_tds": 2,
        "passing_interceptions": 1,
        "carries": 4,
        "rushing_yards": 20,
        "rushing_tds": 0,
        "targets": 0,
        "receptions": 0,
        "receiving_yards": 0,
        "receiving_tds": 0,
        "fantasy_points": 20.0,
        "fantasy_points_ppr": 20.0,
    }
    row.update(overrides)
    return WeeklyFantasyStat(**row)


class AnalyticsApiTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

        self.database = TestingSessionLocal()
        self.database.add_all(
            [
                team("BUF", "Buffalo Bills"),
                team("MIA", "Miami Dolphins"),
                team("KC", "Kansas City Chiefs"),
                player("00-QB1", "Josh Allen", "QB", "BUF"),
                player("00-WR1", "Stefon Diggs", "WR", "BUF"),
                player("00-RB1", "James Cook", "RB", "BUF"),
                player("00-QB2", "Patrick Mahomes", "QB", "KC"),
                game("2025_01_BUF_MIA", 1),
                game("2025_02_BUF_MIA", 2),
                game("2025_01_KC_MIA", 1, away="KC", home="MIA"),
            ]
        )
        self.database.add_all(
            [
                weekly_stat(),
                weekly_stat(
                    game_id="2025_02_BUF_MIA",
                    week=2,
                    attempts=35,
                    completions=25,
                    passing_yards=300,
                    passing_tds=3,
                    passing_interceptions=0,
                    carries=5,
                    rushing_yards=35,
                    fantasy_points=28.4,
                    fantasy_points_ppr=28.4,
                ),
                weekly_stat(
                    player_id="00-WR1",
                    game_id="2025_01_BUF_MIA",
                    position="WR",
                    attempts=0,
                    completions=0,
                    passing_yards=0,
                    passing_tds=0,
                    passing_interceptions=0,
                    carries=0,
                    rushing_yards=0,
                    rushing_tds=0,
                    targets=10,
                    receptions=7,
                    receiving_yards=90,
                    receiving_tds=1,
                    fantasy_points=15.0,
                    fantasy_points_ppr=22.0,
                ),
                weekly_stat(
                    player_id="00-RB1",
                    game_id="2025_01_BUF_MIA",
                    position="RB",
                    attempts=0,
                    completions=0,
                    passing_yards=0,
                    passing_tds=0,
                    passing_interceptions=0,
                    carries=18,
                    rushing_yards=120,
                    rushing_tds=1,
                    targets=3,
                    receptions=2,
                    receiving_yards=18,
                    receiving_tds=0,
                    fantasy_points=19.8,
                    fantasy_points_ppr=21.8,
                ),
                weekly_stat(
                    player_id="00-QB2",
                    game_id="2025_01_KC_MIA",
                    team="KC",
                    position="QB",
                    attempts=38,
                    completions=24,
                    passing_yards=280,
                    passing_tds=2,
                    passing_interceptions=0,
                    carries=2,
                    rushing_yards=5,
                    fantasy_points=21.7,
                    fantasy_points_ppr=21.7,
                ),
            ]
        )
        self.database.commit()

    def tearDown(self):
        self.database.close()
        Base.metadata.drop_all(bind=engine)

    def test_fantasy_leaders_success_and_filters(self):
        payload = get_fantasy_leaders(
            database=self.database,
            season=2025,
            scoring_format="ppr",
            team="BUF",
            position="QB",
            season_type=None,
            limit=50,
            minimum_games=2,
        )

        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0].player_id, "00-QB1")
        self.assertEqual(payload[0].games_played, 2)
        self.assertEqual(payload[0].total_fantasy_points, 48.4)
        self.assertEqual(payload[0].fantasy_points_per_game, 24.2)

    def test_passing_leaders_success(self):
        payload = get_passing_leaders(
            database=self.database,
            season=2025,
            season_type=None,
            team=None,
            limit=50,
            minimum_attempts=40,
        )

        self.assertEqual(payload[0].player_id, "00-QB1")
        self.assertEqual(payload[0].passing_yards, 550.0)
        self.assertEqual(payload[0].attempts, 65)
        self.assertEqual(payload[0].completion_percentage, 69.23)
        self.assertIsNone(payload[0].passing_fantasy_points)

    def test_rushing_and_receiving_leaders_success(self):
        rushing = get_rushing_leaders(
            database=self.database,
            season=2025,
            season_type=None,
            team=None,
            position="RB",
            limit=50,
            minimum_carries=1,
        )
        receiving = get_receiving_leaders(
            database=self.database,
            season=2025,
            season_type=None,
            team=None,
            position="WR",
            limit=50,
            minimum_targets=1,
        )

        self.assertEqual(rushing[0].player_id, "00-RB1")
        self.assertEqual(rushing[0].yards_per_carry, 6.67)
        self.assertEqual(receiving[0].player_id, "00-WR1")
        self.assertEqual(receiving[0].catch_percentage, 70.0)
        self.assertEqual(receiving[0].yards_per_reception, 12.86)

    def test_weekly_leaders_success_and_empty_results(self):
        payload = get_weekly_leaders(
            database=self.database,
            season=2025,
            week=2,
            scoring_format="ppr",
            position=None,
            team=None,
            limit=50,
        )
        empty = get_weekly_leaders(
            database=self.database,
            season=2025,
            week=3,
            scoring_format="ppr",
            position=None,
            team=None,
            limit=50,
        )

        self.assertEqual(payload[0].player_id, "00-QB1")
        self.assertEqual(payload[0].fantasy_points, 28.4)
        self.assertEqual(empty, [])

    def test_player_season_summary_and_compare(self):
        summary = get_player_season_summary(
            gsis_id="00-QB1",
            database=self.database,
            season=2025,
            season_type=None,
            scoring_format="standard",
        )
        comparison = compare_players(
            database=self.database,
            player_id_1="00-QB1",
            player_id_2="00-QB2",
            season=2025,
            season_type=None,
            scoring_format="ppr",
        )

        self.assertEqual(summary.passing_tds, 5)
        self.assertEqual(summary.teams, ["BUF"])
        self.assertEqual(
            comparison.differences["total_fantasy_points"],
            26.7,
        )

    def test_team_fantasy_summary(self):
        payload = get_team_fantasy_summary(
            team_abbr="BUF",
            database=self.database,
            season=2025,
            season_type=None,
        )

        self.assertEqual(payload.team, "BUF")
        self.assertEqual(payload.totals.player_games, 4)
        self.assertEqual(payload.passing_leaders[0].player_id, "00-QB1")
        self.assertEqual(payload.rushing_leaders[0].player_id, "00-RB1")
        self.assertEqual(payload.receiving_leaders[0].player_id, "00-WR1")

    def test_404_cases(self):
        with self.assertRaises(HTTPException) as missing_team:
            get_fantasy_leaders(
                database=self.database,
                season=2025,
                scoring_format="ppr",
                position=None,
                team="XXX",
                season_type=None,
                limit=50,
                minimum_games=1,
            )

        with self.assertRaises(HTTPException) as missing_player:
            get_player_season_summary(
                gsis_id="00-MISSING",
                database=self.database,
                season=2025,
                season_type=None,
                scoring_format="ppr",
            )

        with self.assertRaises(HTTPException) as missing_team_summary:
            get_team_fantasy_summary(
                team_abbr="XXX",
                database=self.database,
                season=2025,
                season_type=None,
            )

        self.assertEqual(missing_team.exception.status_code, 404)
        self.assertEqual(missing_player.exception.status_code, 404)
        self.assertEqual(missing_team_summary.exception.status_code, 404)

    def test_player_search_can_include_team_defenses(self):
        payload = list_players(
            database=self.database,
            page=1,
            page_size=10,
            search="chiefs",
            team=None,
            position=None,
            status=None,
            include_team_defenses=True,
            season=2025,
        )

        self.assertEqual(payload.players[0].gsis_id, "TEAM-DEF-KC")
        self.assertEqual(payload.players[0].display_name, "Kansas City Chiefs Defense")
        self.assertEqual(payload.players[0].position, "DST")
        self.assertEqual(payload.players[0].latest_team, "KC")

    def test_player_search_team_defenses_support_common_chiefs_typo(self):
        payload = list_players(
            database=self.database,
            page=1,
            page_size=10,
            search="cheifs",
            team=None,
            position=None,
            status=None,
            include_team_defenses=True,
            season=2025,
        )

        self.assertEqual(len(payload.players), 1)
        self.assertEqual(payload.players[0].gsis_id, "TEAM-DEF-KC")

    def test_team_defense_profile_and_weekly_allowed_stats(self):
        defense = get_player(
            gsis_id="TEAM-DEF-MIA",
            database=self.database,
        )
        weekly = get_player_weekly_stats(
            gsis_id="TEAM-DEF-MIA",
            database=self.database,
            season=2025,
        )

        self.assertEqual(defense.gsis_id, "TEAM-DEF-MIA")
        self.assertEqual(defense.display_name, "Miami Dolphins Defense")
        self.assertEqual(defense.position, "DST")
        self.assertEqual(weekly.player_id, "TEAM-DEF-MIA")
        self.assertEqual(weekly.total_records, 3)
        self.assertEqual(weekly.records[0].team, "MIA")
        self.assertEqual(weekly.records[0].opponent_team, "BUF")


if __name__ == "__main__":
    unittest.main()
