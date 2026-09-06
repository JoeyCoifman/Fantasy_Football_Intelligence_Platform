"""Behavioral integration tests for the native league season platform."""

import os
import unittest
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401
from app.database import Base
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.game import Game
from models.league_membership import LeagueMembership
from models.league_season import (
    FantasyTeamSeason,
    LeagueMatchup,
    LeagueNotification,
    LeagueTrade,
    WaiverClaim,
)
from models.player import Player
from models.team import Team
from models.user import User
from models.weekly_fantasy_stat import WeeklyFantasyStat
from schemas.league_season import LineupAssignment
from schemas.fantasy_league import FantasyLeagueUpdate
from services.league_season import (
    LeagueOperationError,
    apply_roster_transaction,
    finalize_week,
    generate_schedule,
    get_lineup_response,
    get_or_create_season,
    get_playoffs,
    list_player_availability,
    list_week_matchups,
    process_waivers,
    propose_trade,
    require_user_team,
    respond_to_trade,
    round_robin_pairs,
    set_weekly_lineup,
    standings,
    submit_waiver_claim,
)
from services.league_settings import update_fantasy_league


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
USER_IDS = [
    UUID(f"a{index + 1:07x}-aaaa-4aaa-8aaa-{index + 1:012x}")
    for index in range(8)
]
OUTSIDER_ID = UUID("ffffffff-aaaa-4aaa-8aaa-ffffffffffff")


class LeagueSeasonPlatformTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        self.database = TestingSessionLocal()
        self.seed_league()

    def tearDown(self):
        self.database.close()
        Base.metadata.drop_all(bind=engine)

    def seed_league(self):
        league = FantasyLeague(
            id=19,
            name="League 19",
            provider="fantasy_iq",
            season=2026,
            commissioner_user_id=USER_IDS[0],
            team_count=8,
            scoring_format="ppr",
            reception_points=1.0,
            qb_slots=0,
            rb_slots=1,
            wr_slots=0,
            te_slots=0,
            flex_slots=0,
            superflex_slots=0,
            dst_slots=0,
            bench_slots=1,
            ir_slots=0,
            use_faab=True,
            faab_budget=100,
            waiver_rule="game_time",
            waiver_priority_rule="rolling",
            waiver_clear_day="wednesday",
            waiver_clear_time="03:00",
            trade_review_hours=0,
            trade_deadline_week=12,
            playoff_team_count=4,
            playoff_start_week=15,
            draft_status="complete",
        )
        self.database.add_all(
            [
                Team(team_abbr="BUF", team_name="Buffalo Bills"),
                Team(team_abbr="KC", team_name="Kansas City Chiefs"),
                league,
                User(id=OUTSIDER_ID, email="outside@example.com", display_name="Outside"),
                Game(
                    game_id="2026_01_BUF_KC",
                    season=2026,
                    game_type="REG",
                    week=1,
                    gameday=date(2026, 9, 10),
                    gametime=time(20, 0),
                    away_team="BUF",
                    home_team="KC",
                ),
            ]
        )
        for index, user_id in enumerate(USER_IDS, start=1):
            player_id = f"00-RB{index}"
            self.database.add_all(
                [
                    User(
                        id=user_id,
                        email=f"manager{index}@example.com",
                        display_name=f"Manager {index}",
                    ),
                    LeagueMembership(
                        league_id=19,
                        user_id=user_id,
                        role="commissioner" if index == 1 else "member",
                        status="active",
                    ),
                    FantasyTeam(
                        id=100 + index,
                        league_id=19,
                        name=f"Team {index}",
                        draft_position=index,
                        user_id=user_id,
                        owner_name=f"Manager {index}",
                    ),
                    Player(
                        gsis_id=player_id,
                        display_name=f"Running Back {index}",
                        position="RB",
                        latest_team="BUF",
                    ),
                    FantasyRosterPlayer(
                        league_id=19,
                        fantasy_team_id=100 + index,
                        player_id=player_id,
                        roster_slot="RB-1",
                        is_starter=True,
                    ),
                    WeeklyFantasyStat(
                        player_id=player_id,
                        game_id="2026_01_BUF_KC",
                        season=2026,
                        week=1,
                        season_type="REG",
                        team="BUF",
                        opponent_team="KC",
                        position="RB",
                        rushing_yards=float(index * 10),
                        receptions=index,
                    ),
                ]
            )
        for suffix in ("FA", "W", "EXTRA"):
            self.database.add(
                Player(
                    gsis_id=f"00-{suffix}",
                    display_name=f"Free Agent {suffix}",
                    position="RB",
                    latest_team="KC",
                )
            )
        self.database.commit()

    def test_lineup_uses_roster_settings_and_rejects_missing_starter(self):
        league = self.database.get(FantasyLeague, 19)
        team = self.database.get(FantasyTeam, 101)
        self.database.add_all(
            [
                Player(
                    gsis_id="00-K1",
                    display_name="Test Kicker",
                    position="K",
                    latest_team="KC",
                ),
                FantasyRosterPlayer(
                    league_id=19,
                    fantasy_team_id=team.id,
                    player_id="00-K1",
                    roster_slot="K-1",
                    is_starter=True,
                ),
            ]
        )
        self.database.commit()
        get_or_create_season(self.database, league)

        with self.assertRaisesRegex(LeagueOperationError, "Starting slot RB1"):
            set_weekly_lineup(
                database=self.database,
                league_id=19,
                user_id=USER_IDS[0],
                week=1,
                assignments=[
                    LineupAssignment(player_id="00-RB1", slot="BENCH1"),
                    LineupAssignment(player_id="00-K1", slot="K1"),
                ],
            )

        response = set_weekly_lineup(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
            week=1,
            assignments=[
                LineupAssignment(player_id="00-RB1", slot="RB1"),
                LineupAssignment(player_id="00-K1", slot="K1"),
            ],
        )
        self.assertEqual(response.players[0].slot, "RB1")
        self.assertEqual(response.starter_points, 2.0)
        self.assertEqual(get_lineup_response(self.database, league, team, 1).starter_points, 2.0)

    def test_generate_schedule_replaces_an_unplayed_partial_schedule(self):
        first_schedule = generate_schedule(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
        )
        first_matchup_id = self.database.scalar(
            select(LeagueMatchup.id)
            .where(LeagueMatchup.league_id == 19)
            .order_by(LeagueMatchup.id)
        )
        self.database.execute(
            delete(LeagueMatchup).where(LeagueMatchup.id == first_matchup_id)
        )
        self.database.commit()

        repaired_schedule = generate_schedule(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
        )

        self.assertEqual(first_schedule.matchups_created, 56)
        self.assertEqual(repaired_schedule.matchups_created, 56)
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(LeagueMatchup).where(
                    LeagueMatchup.league_id == 19,
                    LeagueMatchup.matchup_type == "regular",
                )
            ),
            56,
        )
        self.assertEqual(
            len(list_week_matchups(self.database, 19, USER_IDS[0], 1)),
            4,
        )

    def test_full_regular_season_transaction_flow(self):
        first_schedule = generate_schedule(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
        )
        second_schedule = generate_schedule(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
        )
        self.assertEqual(first_schedule.matchups_created, 56)
        self.assertEqual(second_schedule.matchups_created, 0)
        self.assertEqual(
            len(list_week_matchups(self.database, 19, USER_IDS[0], 1)),
            4,
        )

        first_final = finalize_week(
            database=self.database,
            league_id=19,
            week=1,
            user_id=USER_IDS[0],
        )
        second_final = finalize_week(
            database=self.database,
            league_id=19,
            week=1,
            user_id=USER_IDS[0],
        )
        self.assertEqual(first_final.finalized_matchups, 4)
        self.assertEqual(second_final.finalized_matchups, 0)
        self.assertEqual(second_final.already_finalized_matchups, 4)
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(LeagueNotification).where(
                    LeagueNotification.notification_type == "matchup_result"
                )
            ),
            8,
        )

        season = get_or_create_season(
            self.database,
            self.database.get(FantasyLeague, 19),
        )
        self.assertEqual(season.status, "regular")
        with self.assertRaisesRegex(ValueError, "season begins"):
            update_fantasy_league(
                database=self.database,
                league_id=19,
                payload=FantasyLeagueUpdate(reception_points=0.5),
            )
        table = standings(self.database, 19, USER_IDS[0])
        self.assertEqual(sum(row.wins for row in table), 4)
        self.assertGreater(table[0].points_for, table[-1].points_for)

        add_result = apply_roster_transaction(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
            add_player_id="00-FA",
            drop_player_id=None,
        )
        self.assertEqual(add_result.added_player_id, "00-FA")
        added_slot = self.database.scalar(
            select(FantasyRosterPlayer.roster_slot).where(
                FantasyRosterPlayer.league_id == 19,
                FantasyRosterPlayer.player_id == "00-FA",
            )
        )
        self.assertEqual(added_slot, "BENCH1")
        with self.assertRaisesRegex(LeagueOperationError, "already rostered"):
            apply_roster_transaction(
                database=self.database,
                league_id=19,
                user_id=USER_IDS[1],
                add_player_id="00-FA",
                drop_player_id=None,
            )

        low_claim = submit_waiver_claim(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[2],
            player_id="00-W",
            drop_player_id=None,
            bid_amount=5,
        )
        high_claim = submit_waiver_claim(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[1],
            player_id="00-W",
            drop_player_id=None,
            bid_amount=10,
        )
        for claim_id in (low_claim.id, high_claim.id):
            claim = self.database.get(WaiverClaim, claim_id)
            claim.process_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.database.commit()
        waiver_result = process_waivers(database=self.database, league_id=19)
        self.assertEqual(waiver_result.successful_claims, 1)
        self.assertEqual(self.database.get(WaiverClaim, high_claim.id).status, "successful")
        winner_state = self.database.scalar(
            select(FantasyTeamSeason).where(FantasyTeamSeason.team_id == 102)
        )
        self.assertEqual(winner_state.faab_remaining, 90)

        trade = propose_trade(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
            recipient_team_id=102,
            offered_player_ids=["00-RB1"],
            requested_player_ids=["00-RB2"],
            message="Starter swap",
        )
        completed = respond_to_trade(
            database=self.database,
            league_id=19,
            trade_id=trade.id,
            user_id=USER_IDS[1],
            action="accept",
        )
        self.assertEqual(completed.status, "completed")
        self.assertEqual(self.database.get(LeagueTrade, trade.id).status, "completed")
        self.assertEqual(
            self.database.scalar(
                select(FantasyRosterPlayer.fantasy_team_id).where(
                    FantasyRosterPlayer.league_id == 19,
                    FantasyRosterPlayer.player_id == "00-RB1",
                )
            ),
            102,
        )

    def test_round_robin_supports_every_team_count_from_four_through_twelve(self):
        for team_count in range(4, 13):
            with self.subTest(team_count=team_count):
                rounds = round_robin_pairs(list(range(1, team_count + 1)))
                expected_rounds = team_count - 1 if team_count % 2 == 0 else team_count
                self.assertEqual(len(rounds), expected_rounds)
                all_pairs = set()
                for pairs in rounds:
                    teams_in_round = [team for pair in pairs for team in pair]
                    self.assertEqual(len(teams_in_round), len(set(teams_in_round)))
                    all_pairs.update(frozenset(pair) for pair in pairs)
                self.assertEqual(len(all_pairs), team_count * (team_count - 1) // 2)

    def test_league_player_pool_includes_every_active_team_defense(self):
        for index in range(30):
            abbreviation = f"X{index:02d}"
            self.database.add(Team(team_abbr=abbreviation, team_name=f"Team {index:02d}"))
        self.database.commit()

        players = list_player_availability(
            database=self.database,
            league_id=19,
            user_id=USER_IDS[0],
            search=None,
            position="DST",
            limit=100,
        )

        self.assertEqual(len(players), 32)
        self.assertTrue(all(player.position == "DST" for player in players))
        self.assertIn("TEAM-DEF-BUF", {player.player_id for player in players})

    def test_playoff_setting_changes_seed_count(self):
        generate_schedule(database=self.database, league_id=19, user_id=USER_IDS[0])
        league = self.database.get(FantasyLeague, 19)
        season = get_or_create_season(self.database, league)
        states = list(
            self.database.scalars(
                select(FantasyTeamSeason).where(FantasyTeamSeason.league_id == 19)
            ).all()
        )
        for index, state in enumerate(states):
            state.wins = 10 - index
            state.losses = index
            state.points_for = 1000 - index
        self.database.commit()

        finalize_week(database=self.database, league_id=19, week=14, user_id=USER_IDS[0])
        bracket = get_playoffs(self.database, 19, USER_IDS[0])
        self.assertEqual(bracket.playoff_team_count, 4)
        self.assertEqual(len(bracket.matchups), 2)
        self.assertTrue(all(matchup.playoff_round == "semifinal" for matchup in bracket.matchups))
        self.assertIsNotNone(season.playoff_seeded_at)

        semifinal_result = finalize_week(
            database=self.database,
            league_id=19,
            week=15,
            user_id=USER_IDS[0],
        )
        self.assertEqual(semifinal_result.finalized_matchups, 2)
        championship = get_playoffs(self.database, 19, USER_IDS[0])
        self.assertEqual(len(championship.matchups), 3)
        self.assertEqual(championship.matchups[-1].playoff_round, "championship")

        championship_result = finalize_week(
            database=self.database,
            league_id=19,
            week=16,
            user_id=USER_IDS[0],
        )
        self.assertEqual(championship_result.finalized_matchups, 1)
        completed = get_playoffs(self.database, 19, USER_IDS[0])
        self.assertEqual(completed.status, "complete")
        self.assertIsNotNone(completed.champion_team_id)
        self.assertIsNotNone(completed.runner_up_team_id)
        self.assertNotEqual(
            completed.champion_team_id,
            completed.runner_up_team_id,
        )

    def test_non_member_cannot_control_a_team(self):
        with self.assertRaisesRegex(LeagueOperationError, "access"):
            require_user_team(self.database, 19, OUTSIDER_ID)


if __name__ == "__main__":
    unittest.main()
