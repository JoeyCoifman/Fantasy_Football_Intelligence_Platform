"""Tests for database-backed fantasy team API routes."""

import os
import unittest

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes.fantasy_team import (
    add_fantasy_roster_player,
    create_fantasy_league,
    create_fantasy_team,
    delete_fantasy_league,
    delete_fantasy_roster_player,
    delete_fantasy_team,
    get_fantasy_team,
    get_fantasy_team_roster,
    replace_fantasy_team_roster,
    update_fantasy_league,
    update_fantasy_roster_player,
)
from app.database import Base
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.player import Player
from models.team import Team
from schemas.fantasy_team import (
    FantasyLeagueCreate,
    FantasyLeagueUpdate,
    FantasyRosterPlayerCreate,
    FantasyRosterPlayerUpdate,
    FantasyTeamCreate,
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


class FantasyTeamApiTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

        self.database = TestingSessionLocal()
        self.database.add_all(
            [
                team("BUF", "Buffalo Bills"),
                team("KC", "Kansas City Chiefs"),
                team("MIA", "Miami Dolphins"),
                player("00-QB1", "Josh Allen", "QB"),
                player("00-RB1", "James Cook", "RB"),
                player("00-RB2", "Ray Davis", "RB"),
                player("00-WR1", "Khalil Shakir", "WR"),
                player("00-TE1", "Dalton Kincaid", "TE"),
            ]
        )
        self.database.commit()

    def tearDown(self):
        self.database.close()
        Base.metadata.drop_all(bind=engine)

    def create_league_and_team(self) -> tuple[int, int]:
        league = create_fantasy_league(
            payload=FantasyLeagueCreate(
                name="Home League",
                season=2025,
                scoring_format="ppr",
                team_count=12,
            ),
            database=self.database,
        )
        fantasy_team = create_fantasy_team(
            payload=FantasyTeamCreate(
                league_id=league.id,
                name="My Team",
                owner_name="Joey",
            ),
            database=self.database,
        )

        return league.id, fantasy_team.id

    def test_create_manual_league_and_user_team(self):
        league_id, team_id = self.create_league_and_team()

        league = self.database.get(FantasyLeague, league_id)
        fantasy_team = self.database.get(FantasyTeam, team_id)

        self.assertIsNotNone(league)
        self.assertEqual(league.provider, "manual")
        self.assertEqual(league.scoring_format, "ppr")
        self.assertIsNotNone(fantasy_team)
        self.assertTrue(fantasy_team.is_user_team)

    def test_league_draft_rounds_fill_starters_and_bench(self):
        league = create_fantasy_league(
            payload=FantasyLeagueCreate(
                name="Short Draft League",
                season=2026,
                scoring_format="ppr",
                team_count=12,
                draft_rounds=3,
                superflex_slots=1,
            ),
            database=self.database,
        )

        self.assertEqual(
            league.draft_rounds,
            17,
        )

        updated_league = update_fantasy_league(
            league_id=league.id,
            payload=FantasyLeagueUpdate(
                draft_rounds=5,
                bench_slots=4,
            ),
            database=self.database,
        )

        self.assertEqual(
            updated_league.draft_rounds,
            14,
        )

    def test_add_valid_qb_to_qb_slot_and_rb_to_flex(self):
        _, team_id = self.create_league_and_team()

        qb = add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )
        rb = add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-RB1",
                roster_slot="FLEX-1",
                is_starter=True,
            ),
            database=self.database,
        )

        self.assertEqual(qb.display_name, "Josh Allen")
        self.assertEqual(rb.roster_slot, "FLEX-1")

    def test_add_team_defense_to_dst_slot(self):
        _, team_id = self.create_league_and_team()

        defense = add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="TEAM-DEF-KC",
                roster_slot="DST-1",
                is_starter=True,
            ),
            database=self.database,
        )

        saved_defense = self.database.get(Player, "TEAM-DEF-KC")

        self.assertEqual(
            defense.display_name,
            "Kansas City Chiefs Defense",
        )
        self.assertEqual(defense.position, "DST")
        self.assertIsNotNone(saved_defense)
        self.assertEqual(saved_defense.latest_team, "KC")

    def test_reject_team_defense_outside_dst_or_bench_slot(self):
        _, team_id = self.create_league_and_team()

        with self.assertRaises(HTTPException) as error:
            add_fantasy_roster_player(
                team_id=team_id,
                payload=FantasyRosterPlayerCreate(
                    player_id="TEAM-DEF-MIA",
                    roster_slot="FLEX-1",
                    is_starter=True,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_reject_wr_in_qb_slot(self):
        _, team_id = self.create_league_and_team()

        with self.assertRaises(HTTPException) as error:
            add_fantasy_roster_player(
                team_id=team_id,
                payload=FantasyRosterPlayerCreate(
                    player_id="00-WR1",
                    roster_slot="QB-1",
                    is_starter=True,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_reject_duplicate_player(self):
        _, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        with self.assertRaises(HTTPException) as error:
            add_fantasy_roster_player(
                team_id=team_id,
                payload=FantasyRosterPlayerCreate(
                    player_id="00-QB1",
                    roster_slot="BENCH-1",
                    is_starter=False,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_reject_duplicate_slot(self):
        _, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-RB1",
                roster_slot="RB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        with self.assertRaises(HTTPException) as error:
            add_fantasy_roster_player(
                team_id=team_id,
                payload=FantasyRosterPlayerCreate(
                    player_id="00-RB2",
                    roster_slot="RB-1",
                    is_starter=True,
                ),
                database=self.database,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_move_starter_to_bench(self):
        _, team_id = self.create_league_and_team()
        roster_player = add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        updated = update_fantasy_roster_player(
            team_id=team_id,
            roster_player_id=roster_player.id,
            payload=FantasyRosterPlayerUpdate(
                roster_slot="BENCH-1",
                is_starter=False,
            ),
            database=self.database,
        )

        self.assertEqual(updated.roster_slot, "BENCH-1")
        self.assertFalse(updated.is_starter)

    def test_remove_roster_player(self):
        _, team_id = self.create_league_and_team()
        roster_player = add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        delete_fantasy_roster_player(
            team_id=team_id,
            roster_player_id=roster_player.id,
            database=self.database,
        )

        self.assertEqual(
            get_fantasy_team_roster(
                team_id=team_id,
                database=self.database,
            ),
            [],
        )

    def test_full_roster_replacement(self):
        _, team_id = self.create_league_and_team()

        roster = replace_fantasy_team_roster(
            team_id=team_id,
            payload=[
                FantasyRosterPlayerCreate(
                    player_id="00-QB1",
                    roster_slot="QB-1",
                    is_starter=True,
                ),
                FantasyRosterPlayerCreate(
                    player_id="00-RB1",
                    roster_slot="FLEX-1",
                    is_starter=True,
                ),
            ],
            database=self.database,
        )

        self.assertEqual(len(roster), 2)
        self.assertEqual(roster[0].roster_slot, "FLEX-1")
        self.assertEqual(roster[1].roster_slot, "QB-1")

    def test_full_roster_replacement_accepts_team_defense(self):
        _, team_id = self.create_league_and_team()

        roster = replace_fantasy_team_roster(
            team_id=team_id,
            payload=[
                FantasyRosterPlayerCreate(
                    player_id="TEAM-DEF-MIA",
                    roster_slot="DST-1",
                    is_starter=True,
                )
            ],
            database=self.database,
        )

        self.assertEqual(len(roster), 1)
        self.assertEqual(roster[0].player_id, "TEAM-DEF-MIA")
        self.assertEqual(
            roster[0].display_name,
            "Miami Dolphins Defense",
        )

    def test_full_roster_replacement_rolls_back_on_invalid_entry(self):
        _, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        with self.assertRaises(HTTPException):
            replace_fantasy_team_roster(
                team_id=team_id,
                payload=[
                    FantasyRosterPlayerCreate(
                        player_id="00-WR1",
                        roster_slot="QB-1",
                        is_starter=True,
                    )
                ],
                database=self.database,
            )

        roster = get_fantasy_team_roster(
            team_id=team_id,
            database=self.database,
        )

        self.assertEqual(len(roster), 1)
        self.assertEqual(roster[0].player_id, "00-QB1")

    def test_delete_team_cascades_roster(self):
        _, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        delete_fantasy_team(
            team_id=team_id,
            database=self.database,
        )

        roster_count = self.database.scalar(
            select(FantasyRosterPlayer)
        )
        self.assertIsNone(roster_count)

    def test_delete_league_cascades_teams_and_rosters(self):
        league_id, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )

        delete_fantasy_league(
            league_id=league_id,
            database=self.database,
        )

        self.assertEqual(
            self.database.scalars(
                select(FantasyTeam)
            ).all(),
            [],
        )
        self.assertEqual(
            self.database.scalars(
                select(FantasyRosterPlayer)
            ).all(),
            [],
        )

    def test_team_detail_counts_and_open_slots(self):
        _, team_id = self.create_league_and_team()
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            ),
            database=self.database,
        )
        add_fantasy_roster_player(
            team_id=team_id,
            payload=FantasyRosterPlayerCreate(
                player_id="00-RB1",
                roster_slot="BENCH-1",
                is_starter=False,
            ),
            database=self.database,
        )

        detail = get_fantasy_team(
            team_id=team_id,
            database=self.database,
        )

        self.assertEqual(detail.total_players, 2)
        self.assertEqual(detail.starter_count, 1)
        self.assertEqual(detail.bench_count, 1)
        self.assertEqual(detail.open_starter_slots, 8)
        self.assertEqual(detail.position_counts["QB"], 1)
        self.assertEqual(detail.position_counts["RB"], 1)


if __name__ == "__main__":
    unittest.main()
