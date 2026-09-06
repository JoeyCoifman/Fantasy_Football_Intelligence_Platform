"""Tests for authenticated native Fantasy IQ league API routes."""

import os
import unittest
from datetime import datetime, timedelta, timezone
from uuid import UUID

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401
from app.auth import get_current_user
from app.database import Base, get_db
from app.main import app
from api.routes.draft_assistant import get_optional_user_id
from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.draft_pick import DraftPick
from models.draft_session import DraftSession
from models.league_commissioner_request import (
    LeagueCommissionerRequest,
)
from models.league_membership import LeagueMembership
from models.league_season import (
    FantasyTeamSeason,
    LeagueNotification,
    LeagueSeason,
    LeagueTransaction,
)
from models.player import Player
from models.player_projection_2026 import PlayerProjection2026
from models.team import Team
from models.user import User
from scripts.cleanup_dev_leagues import (
    collect_cleanup_plan,
    execute_cleanup_plan,
)
from scripts.claim_commissioner_spots import (
    collect_commissioner_spot_plan,
    execute_commissioner_spot_plan,
)


COMMISSIONER_ID = UUID("d2822518-6e5d-47c1-a1f4-98c2e9f19dbc")
MEMBER_ID = UUID("6b796541-3f09-4275-b6bd-96df289f57d4")
INVITED_ID = UUID("9fb01954-8c57-4f1a-a032-f5f1c7f5b319")
OUTSIDER_ID = UUID("1adbe5b5-f5f8-42d5-9bbf-162e6dbb6ea5")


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


def override_get_db():
    database = TestingSessionLocal()

    try:
        yield database
    finally:
        database.close()


def current_user_override(user_id: UUID):
    def _override():
        database = TestingSessionLocal()
        try:
            return database.get(User, user_id)
        finally:
            database.close()

    return _override


def league_payload(**overrides):
    payload = {
        "name": "Native League",
        "season": 2026,
        "scoring_format": "ppr",
        "team_count": 10,
        "qb_slots": 1,
        "rb_slots": 2,
        "wr_slots": 2,
        "te_slots": 1,
        "flex_slots": 1,
        "superflex_slots": 0,
        "dst_slots": 1,
        "bench_slots": 7,
        "ir_slots": 0,
        "draft_type": "snake",
        "draft_rounds": 15,
        "use_faab": False,
        "faab_budget": None,
        "playoff_team_count": 6,
        "playoff_start_week": 15,
        "reception_points": 1,
        "passing_yards_per_point": 25,
        "passing_td_points": 4,
        "interception_points": -2,
        "rushing_yards_per_point": 10,
        "rushing_td_points": 6,
        "receiving_yards_per_point": 10,
        "receiving_td_points": 6,
    }
    payload.update(overrides)
    return payload


class NativeLeagueApiTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        self.database = TestingSessionLocal()
        self.seed_core_data()

    def tearDown(self):
        self.database.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)

    def authenticate_as(self, user_id: UUID):
        app.dependency_overrides[get_current_user] = current_user_override(
            user_id
        )
        app.dependency_overrides[get_optional_user_id] = lambda: user_id

    def seed_core_data(self):
        self.database.add_all(
            [
                User(
                    id=COMMISSIONER_ID,
                    email="commissioner@example.com",
                    display_name="Joey Commissioner",
                ),
                User(
                    id=MEMBER_ID,
                    email="member@example.com",
                    display_name="Fantasy IQ Member",
                ),
                User(
                    id=INVITED_ID,
                    email="invited@example.com",
                    display_name="Invited User",
                ),
                User(
                    id=OUTSIDER_ID,
                    email="outsider@example.com",
                    display_name="Outsider User",
                ),
                Team(team_abbr="BUF", team_name="Buffalo Bills"),
                Player(
                    gsis_id="00-QB1",
                    display_name="Test QB",
                    position="QB",
                    latest_team="BUF",
                ),
                Player(
                    gsis_id="00-QB2",
                    display_name="Test QB Two",
                    position="QB",
                    latest_team="BUF",
                ),
                Player(
                    gsis_id="00-RB1",
                    display_name="Test RB",
                    position="RB",
                    latest_team="BUF",
                ),
                Player(
                    gsis_id="00-WR1",
                    display_name="Test WR",
                    position="WR",
                    latest_team="BUF",
                ),
                PlayerProjection2026(
                    player_id="00-QB1",
                    season=2026,
                    source="test",
                    scoring_format="ppr",
                    position="QB",
                    projected_ppg=20.0,
                ),
                PlayerProjection2026(
                    player_id="00-QB2",
                    season=2026,
                    source="test",
                    scoring_format="ppr",
                    position="QB",
                    projected_ppg=19.0,
                ),
                PlayerProjection2026(
                    player_id="00-RB1",
                    season=2026,
                    source="test",
                    scoring_format="ppr",
                    position="RB",
                    projected_ppg=18.0,
                ),
                PlayerProjection2026(
                    player_id="00-WR1",
                    season=2026,
                    source="test",
                    scoring_format="ppr",
                    position="WR",
                    projected_ppg=17.0,
                ),
                FantasyLeague(
                    id=19,
                    name="League 19",
                    provider="fantasy_iq",
                    season=2026,
                    team_count=10,
                    scoring_format="ppr",
                    commissioner_user_id=COMMISSIONER_ID,
                ),
                FantasyLeague(
                    id=20,
                    name="Unrelated League",
                    provider="fantasy_iq",
                    season=2026,
                    team_count=10,
                    scoring_format="ppr",
                    commissioner_user_id=OUTSIDER_ID,
                ),
                LeagueMembership(
                    league_id=19,
                    user_id=COMMISSIONER_ID,
                    role="commissioner",
                    status="active",
                ),
                LeagueMembership(
                    league_id=19,
                    user_id=MEMBER_ID,
                    role="member",
                    status="active",
                ),
                LeagueMembership(
                    league_id=20,
                    user_id=OUTSIDER_ID,
                    role="commissioner",
                    status="active",
                ),
                FantasyTeam(
                    id=32,
                    league_id=19,
                    name="Joey's Team",
                    draft_position=1,
                    user_id=COMMISSIONER_ID,
                    owner_name="Joey",
                ),
                FantasyTeam(
                    id=33,
                    league_id=19,
                    name="Fantasy IQ Test Team",
                    draft_position=2,
                    user_id=MEMBER_ID,
                    owner_name="Member",
                ),
                FantasyTeam(
                    id=40,
                    league_id=20,
                    name="Outsider Team",
                    draft_position=1,
                    user_id=OUTSIDER_ID,
                ),
            ]
        )
        self.database.commit()

    def seed_two_team_league(
        self,
        *,
        league_id: int,
        draft_type: str,
        draft_rounds: int,
    ):
        self.database.add_all(
            [
                FantasyLeague(
                    id=league_id,
                    name=f"Two Team {league_id}",
                    provider="fantasy_iq",
                    season=2026,
                    team_count=2,
                    scoring_format="ppr",
                    commissioner_user_id=COMMISSIONER_ID,
                    draft_type=draft_type,
                    draft_rounds=draft_rounds,
                    draft_status="unscheduled",
                ),
                LeagueMembership(
                    league_id=league_id,
                    user_id=COMMISSIONER_ID,
                    role="commissioner",
                    status="active",
                ),
                LeagueMembership(
                    league_id=league_id,
                    user_id=MEMBER_ID,
                    role="member",
                    status="active",
                ),
                FantasyTeam(
                    id=60,
                    league_id=league_id,
                    name="Two Team Commissioner",
                    draft_position=1,
                    user_id=COMMISSIONER_ID,
                    owner_name="Commissioner",
                ),
                FantasyTeam(
                    id=61,
                    league_id=league_id,
                    name="Two Team Member",
                    draft_position=2,
                    user_id=MEMBER_ID,
                    owner_name="Member",
                ),
            ]
        )
        self.database.commit()

    def test_get_leagues_only_returns_current_users_active_leagues(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.get("/api/v1/leagues")

        self.assertEqual(response.status_code, 200)
        league_ids = [item["id"] for item in response.json()]
        self.assertEqual(league_ids, [19])
        self.assertEqual(
            response.json()[0]["current_user_role"],
            "commissioner",
        )

    def test_non_member_cannot_get_another_league(self):
        self.authenticate_as(OUTSIDER_ID)

        response = self.client.get("/api/v1/leagues/19")

        self.assertEqual(response.status_code, 403)

    def test_member_can_get_own_league(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.get("/api/v1/leagues/19")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], 19)
        self.assertEqual(response.json()["current_user_role"], "member")

    def test_commissioner_can_patch_league(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.patch(
            "/api/v1/leagues/19",
            json={
                "name": "Updated League 19",
                "reception_points": 0.5,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Updated League 19")
        self.assertEqual(response.json()["reception_points"], 0.5)

    def test_member_cannot_patch_league(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.patch(
            "/api/v1/leagues/19",
            json={"name": "Member Rename"},
        )

        self.assertEqual(response.status_code, 403)

    def test_create_league_creates_commissioner_ownership_and_membership(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.post(
            "/api/v1/leagues",
            json=league_payload(name="Created Native League"),
        )

        self.assertEqual(response.status_code, 201)
        created = response.json()
        self.assertEqual(created["provider"], "fantasy_iq")
        self.assertEqual(
            created["commissioner_user_id"],
            str(MEMBER_ID),
        )
        self.assertEqual(created["current_user_role"], "commissioner")

        membership = self.database.scalar(
            select(LeagueMembership).where(
                LeagueMembership.league_id == created["id"],
                LeagueMembership.user_id == MEMBER_ID,
            )
        )
        self.assertIsNotNone(membership)
        self.assertEqual(membership.role, "commissioner")
        self.assertEqual(membership.status, "active")

        team = self.database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == created["id"],
                FantasyTeam.user_id == MEMBER_ID,
            )
        )
        self.assertIsNotNone(team)
        self.assertIsNone(team.draft_position)
        self.assertEqual(team.owner_name, "Fantasy IQ Member")
        self.assertTrue(team.is_user_team)

    def test_commissioner_can_launch_shared_league_draft(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/draft/launch",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["league_id"], 19)
        self.assertEqual(response.json()["draft_status"], "live")
        self.assertEqual(response.json()["draft_pick_seconds"], 90)
        self.assertEqual(
            response.json()["enter_url"],
            "/leagues/19/draft/1",
        )

        session = self.database.get(
            DraftSession,
            response.json()["draft_session_id"],
        )
        self.assertIsNotNone(session)
        self.assertEqual(session.league_id, 19)
        self.assertEqual(session.team_count, 10)
        self.assertEqual(session.draft_position, 1)

        league = self.database.get(FantasyLeague, 19)
        self.assertEqual(league.draft_status, "live")
        self.assertEqual(league.status, "drafting")

    def test_commissioner_can_start_draft_countdown(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/draft/countdown",
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["league_id"], 19)
        self.assertEqual(body["draft_status"], "scheduled")
        self.assertEqual(
            body["enter_url"],
            "/leagues/19/draft/1",
        )
        scheduled_at = datetime.fromisoformat(body["draft_scheduled_at"])
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
        seconds_until_start = (
            scheduled_at - datetime.now(timezone.utc)
        ).total_seconds()
        self.assertGreater(seconds_until_start, 50)
        self.assertLessEqual(seconds_until_start, 60)

        session = self.database.get(DraftSession, body["draft_session_id"])
        self.assertIsNone(session.current_pick_started_at)
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(LeagueNotification)
            ),
            2,
        )

        blocked_pick = self.client.post(
            f"/api/v1/draft/sessions/{session.id}/picks",
            json={"player_id": "00-QB1", "is_user_pick": True},
        )
        self.assertEqual(blocked_pick.status_code, 400)
        self.assertEqual(
            blocked_pick.json()["detail"],
            "The draft countdown is still running.",
        )

        league = self.database.get(FantasyLeague, 19)
        league.draft_scheduled_at = datetime.now(timezone.utc) - timedelta(
            seconds=1,
        )
        self.database.commit()

        state = self.client.get("/api/v1/leagues/19/draft")
        self.assertEqual(state.status_code, 200)
        state_body = state.json()
        self.assertEqual(state_body["draft_status"], "live")
        self.assertEqual(state_body["current_overall_pick"], 1)
        self.assertEqual(state_body["current_round"], 1)
        self.assertEqual(state_body["current_pick_in_round"], 1)
        self.assertEqual(state_body["current_draft_spot"], 1)
        self.assertEqual(state_body["current_team_name"], "Joey's Team")
        self.assertEqual(
            state_body["current_manager_name"],
            "Joey Commissioner",
        )
        self.database.refresh(session)
        self.assertIsNotNone(session.current_pick_started_at)

    def test_countdown_assigns_unassigned_teams_before_starting(self):
        for team_id in (32, 33):
            self.database.get(FantasyTeam, team_id).draft_position = None
        self.database.commit()
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/draft/countdown",
        )

        self.assertEqual(response.status_code, 200)
        assigned_positions = {
            self.database.get(FantasyTeam, team_id).draft_position
            for team_id in (32, 33)
        }
        self.assertEqual(assigned_positions, {1, 2})

    def test_countdown_cannot_restart_a_draft_that_already_commenced(self):
        self.authenticate_as(COMMISSIONER_ID)

        first = self.client.post("/api/v1/leagues/19/draft/countdown")
        first_session_id = first.json()["draft_session_id"]

        self.database.add(
            FantasyRosterPlayer(
                fantasy_team_id=32,
                player_id="00-QB1",
                roster_slot="QB-1",
                is_starter=True,
            )
        )
        self.database.commit()

        second = self.client.post("/api/v1/leagues/19/draft/countdown")

        self.assertEqual(second.status_code, 409)
        self.assertIn("already started", second.json()["detail"])
        session = self.database.get(DraftSession, first_session_id)
        self.assertEqual(session.status, "in_progress")
        self.assertIsNotNone(
            self.database.scalar(
                select(FantasyRosterPlayer).where(
                    FantasyRosterPlayer.fantasy_team_id == 32,
                    FantasyRosterPlayer.player_id == "00-QB1",
                )
            )
        )

        state = self.client.get("/api/v1/leagues/19/draft")
        self.assertEqual(state.status_code, 200)
        self.assertEqual(
            state.json()["draft_session_id"],
            first_session_id,
        )
        self.assertEqual(
            state.json()["enter_url"],
            f"/leagues/19/draft/{first_session_id}",
        )

    def test_completed_draft_cannot_be_started_again(self):
        league = self.database.get(FantasyLeague, 19)
        league.draft_status = "complete"
        self.database.commit()
        self.authenticate_as(COMMISSIONER_ID)

        countdown = self.client.post("/api/v1/leagues/19/draft/countdown")
        launch = self.client.post("/api/v1/leagues/19/draft/launch")

        self.assertEqual(countdown.status_code, 409)
        self.assertEqual(launch.status_code, 409)
        self.assertIn("complete", countdown.json()["detail"])

    def test_commissioner_can_remove_member_and_their_league_team_data(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.delete(f"/api/v1/leagues/19/members/{MEMBER_ID}")

        self.assertEqual(response.status_code, 204)
        self.assertIsNone(
            self.database.scalar(
                select(LeagueMembership).where(
                    LeagueMembership.league_id == 19,
                    LeagueMembership.user_id == MEMBER_ID,
                )
            )
        )
        self.assertIsNone(
            self.database.scalar(
                select(FantasyTeam).where(
                    FantasyTeam.league_id == 19,
                    FantasyTeam.user_id == MEMBER_ID,
                )
            )
        )
        self.assertIsNotNone(self.database.get(User, MEMBER_ID))

    def test_member_cannot_remove_people_or_delete_the_league(self):
        self.authenticate_as(MEMBER_ID)

        remove = self.client.delete(
            f"/api/v1/leagues/19/members/{COMMISSIONER_ID}"
        )
        delete_league = self.client.delete("/api/v1/leagues/19")

        self.assertEqual(remove.status_code, 403)
        self.assertEqual(delete_league.status_code, 403)

    def test_commissioner_can_delete_native_league(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.delete("/api/v1/leagues/19")

        self.assertEqual(response.status_code, 204)
        self.assertIsNone(self.database.get(FantasyLeague, 19))

    def test_embedded_draft_session_autopicks_when_clock_expires(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch_response.json()["draft_session_id"]
        league = self.database.get(FantasyLeague, 19)
        session = self.database.get(DraftSession, session_id)
        league.draft_pick_seconds = 1
        session.current_pick_started_at = (
            datetime.now(timezone.utc) - timedelta(seconds=5)
        )
        self.database.commit()

        response = self.client.get(f"/api/v1/draft/sessions/{session_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["picks"][0]["player_id"], "00-QB1")
        pick = self.database.scalar(
            select(DraftPick).where(DraftPick.draft_session_id == session_id)
        )
        self.assertTrue(pick.is_autodraft)
        self.assertEqual(pick.fantasy_team_id, 32)
        self.assertIsNotNone(
            self.database.scalar(
                select(FantasyRosterPlayer).where(
                    FantasyRosterPlayer.fantasy_team_id == 32,
                    FantasyRosterPlayer.player_id == "00-QB1",
                )
            )
        )
        self.assertEqual(response.json()["league_team_grades"], [])

    def test_draft_room_autopicks_when_clock_expires(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch_response.json()["draft_session_id"]
        league = self.database.get(FantasyLeague, 19)
        session = self.database.get(DraftSession, session_id)
        league.draft_pick_seconds = 1
        session.current_pick_started_at = (
            datetime.now(timezone.utc) - timedelta(seconds=5)
        )
        self.database.commit()

        response = self.client.get("/api/v1/leagues/19/draft-room")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["picks"][0]["player_id"], "00-QB1")
        self.assertTrue(response.json()["picks"][0]["is_autodraft"])
        self.assertEqual(response.json()["picks"][0]["fantasy_team_id"], 32)

    def test_missing_draft_spot_skips_to_assigned_ownerless_team(self):
        self.database.add(
            FantasyTeam(
                id=41,
                league_id=19,
                name="Auto Team Five",
                draft_position=5,
                owner_name="Auto Manager",
            )
        )
        self.database.commit()
        self.authenticate_as(COMMISSIONER_ID)
        launch = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch.json()["draft_session_id"]
        session = self.database.get(DraftSession, session_id)
        session.current_overall_pick = 4
        session.current_pick_started_at = datetime.now(timezone.utc) - timedelta(
            seconds=5,
        )
        self.database.commit()

        skipped = self.client.get(f"/api/v1/draft/sessions/{session_id}")
        self.assertEqual(skipped.status_code, 200)
        self.assertEqual(skipped.json()["pick_state"]["overall_pick"], 5)
        self.assertEqual(
            skipped.json()["pick_state"]["team_currently_selecting"],
            5,
        )
        self.assertEqual(skipped.json()["picks"], [])

        league = self.database.get(FantasyLeague, 19)
        session = self.database.get(DraftSession, session_id)
        league.draft_pick_seconds = 1
        session.current_pick_started_at = datetime.now(timezone.utc) - timedelta(
            seconds=5,
        )
        self.database.commit()

        autodrafted = self.client.get(f"/api/v1/draft/sessions/{session_id}")
        self.assertEqual(autodrafted.status_code, 200)
        self.assertEqual(len(autodrafted.json()["picks"]), 1)
        self.assertEqual(autodrafted.json()["picks"][0]["overall_pick"], 5)
        self.assertEqual(autodrafted.json()["picks"][0]["fantasy_team_id"], 41)
        recorded_pick = self.database.scalar(
            select(DraftPick).where(DraftPick.draft_session_id == session_id)
        )
        self.assertTrue(recorded_pick.is_autodraft)
        self.assertEqual(autodrafted.json()["pick_state"]["overall_pick"], 16)

    def test_member_cannot_launch_shared_league_draft(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/draft/launch",
        )

        self.assertEqual(response.status_code, 403)

    def test_season_admin_routes_require_commissioner_and_membership(self):
        self.authenticate_as(MEMBER_ID)
        for method, path in (
            ("post", "/api/v1/leagues/19/schedule"),
            ("post", "/api/v1/leagues/19/waivers/process"),
            ("post", "/api/v1/leagues/19/weeks/1/finalize"),
        ):
            response = getattr(self.client, method)(path)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(
                response.json()["detail"],
                "Commissioner access is required.",
            )

        self.authenticate_as(OUTSIDER_ID)
        overview = self.client.get("/api/v1/leagues/19/overview")
        self.assertEqual(overview.status_code, 403)
        self.assertEqual(
            overview.json()["detail"],
            "You do not have access to this league.",
        )

    def test_member_can_enter_current_shared_league_draft(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post(
            "/api/v1/leagues/19/draft/launch",
        )

        self.authenticate_as(MEMBER_ID)
        response = self.client.get(
            "/api/v1/leagues/19/draft",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["draft_session_id"],
            launch_response.json()["draft_session_id"],
        )
        self.assertEqual(
            response.json()["enter_url"],
            "/leagues/19/draft/1",
        )

    def test_draft_assistant_enforces_native_league_turns(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post(
            "/api/v1/leagues/19/draft/launch",
        )
        session_id = launch_response.json()["draft_session_id"]

        self.authenticate_as(MEMBER_ID)
        denied = self.client.post(
            f"/api/v1/draft/sessions/{session_id}/picks",
            json={
                "player_id": "00-QB1",
                "is_user_pick": True,
            },
        )
        self.assertEqual(denied.status_code, 403)

        self.authenticate_as(COMMISSIONER_ID)
        before_fast_pick = datetime.now(timezone.utc)
        commissioner_pick = self.client.post(
            f"/api/v1/draft/sessions/{session_id}/picks?include_analysis=false",
            json={
                "player_id": "00-QB1",
                "is_user_pick": True,
            },
        )
        self.assertEqual(commissioner_pick.status_code, 200)
        self.assertIsNone(commissioner_pick.json()["board"])
        self.assertIsNone(commissioner_pick.json()["recommendation"])
        self.assertEqual(
            commissioner_pick.json()["pick_state"]["team_currently_selecting"],
            2,
        )
        next_pick_started_at = datetime.fromisoformat(
            commissioner_pick.json()["session"]["current_pick_started_at"]
        )
        if next_pick_started_at.tzinfo is None:
            next_pick_started_at = next_pick_started_at.replace(
                tzinfo=timezone.utc,
            )
        self.assertGreaterEqual(
            next_pick_started_at,
            before_fast_pick,
        )

        self.authenticate_as(MEMBER_ID)
        member_state = self.client.get(f"/api/v1/draft/sessions/{session_id}")
        self.assertEqual(member_state.status_code, 200)
        self.assertTrue(member_state.json()["pick_state"]["is_user_turn"])

        member_pick = self.client.post(
            f"/api/v1/draft/sessions/{session_id}/picks",
            json={
                "player_id": "00-QB2",
                "is_user_pick": True,
            },
        )
        self.assertEqual(member_pick.status_code, 200)
        self.assertTrue(member_pick.json()["pick_state"]["is_user_turn"])
        self.assertEqual(member_pick.json()["pick_state"]["overall_pick"], 19)
        self.assertEqual(
            member_pick.json()["pick_state"]["team_currently_selecting"],
            2,
        )

    def test_multiplayer_room_authorizes_only_current_team(self):
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/19/draft/launch")

        self.authenticate_as(MEMBER_ID)
        denied = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.assertEqual(denied.status_code, 403)

        self.authenticate_as(COMMISSIONER_ID)
        state = self.client.get("/api/v1/leagues/19/draft-room")
        self.assertEqual(state.status_code, 200)
        self.assertEqual(state.json()["current_pick"]["current_team_id"], 32)
        self.assertTrue(state.json()["current_pick"]["is_my_pick"])

        picked = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.assertEqual(picked.status_code, 200)
        self.assertEqual(
            picked.json()["current_pick"]["current_team_id"],
            33,
        )

        repeat = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB2"},
        )
        self.assertEqual(repeat.status_code, 403)

    def test_multiplayer_pick_populates_correct_team_roster(self):
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/19/draft/launch")
        self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )

        commissioner_roster = self.client.get(
            "/api/v1/leagues/19/my-team",
        )
        self.assertEqual(commissioner_roster.status_code, 200)
        self.assertEqual(
            [
                player["player_id"]
                for player in commissioner_roster.json()["roster"]
            ],
            ["00-QB1"],
        )

        self.authenticate_as(MEMBER_ID)
        member_roster = self.client.get(
            "/api/v1/leagues/19/my-team",
        )
        self.assertEqual(member_roster.status_code, 200)
        self.assertEqual(member_roster.json()["roster"], [])

        member_pick = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB2"},
        )
        self.assertEqual(member_pick.status_code, 200)
        self.assertEqual(member_pick.json()["my_roster"][0]["player_id"], "00-QB2")

    def test_drafted_player_cannot_be_drafted_twice(self):
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/19/draft/launch")
        self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )

        self.authenticate_as(MEMBER_ID)
        duplicate = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.assertEqual(duplicate.status_code, 400)

    def test_commissioner_controls_are_protected(self):
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/19/draft/launch")

        pause = self.client.post("/api/v1/leagues/19/draft-room/pause")
        self.assertEqual(pause.status_code, 200)
        self.assertEqual(pause.json()["draft_status"], "paused")

        self.authenticate_as(MEMBER_ID)
        member_pause = self.client.post("/api/v1/leagues/19/draft-room/pause")
        member_undo = self.client.delete(
            "/api/v1/leagues/19/draft-room/picks/latest"
        )
        member_complete = self.client.post(
            "/api/v1/leagues/19/draft-room/complete"
        )
        member_reset = self.client.post("/api/v1/leagues/19/draft-room/reset")
        member_delete = self.client.delete("/api/v1/leagues/19/draft-room")

        self.assertEqual(member_pause.status_code, 403)
        self.assertEqual(member_undo.status_code, 403)
        self.assertEqual(member_complete.status_code, 403)
        self.assertEqual(member_reset.status_code, 403)
        self.assertEqual(member_delete.status_code, 403)

    def test_member_cannot_pick_when_draft_is_paused(self):
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/19/draft/launch")
        self.client.post("/api/v1/leagues/19/draft-room/pause")

        paused_pick = self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )

        self.assertEqual(paused_pick.status_code, 400)

    def test_two_team_snake_order_reverses_in_round_two(self):
        self.seed_two_team_league(
            league_id=31,
            draft_type="snake",
            draft_rounds=2,
        )
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/31/draft/launch")
        first = self.client.post(
            "/api/v1/leagues/31/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["current_pick"]["current_team_id"], 61)

        self.authenticate_as(MEMBER_ID)
        second = self.client.post(
            "/api/v1/leagues/31/draft-room/picks",
            json={"player_id": "00-QB2"},
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["current_pick"]["current_team_id"], 61)

    def test_two_team_linear_order_does_not_reverse(self):
        self.seed_two_team_league(
            league_id=32,
            draft_type="linear",
            draft_rounds=2,
        )
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/32/draft/launch")
        self.client.post(
            "/api/v1/leagues/32/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.authenticate_as(MEMBER_ID)
        second = self.client.post(
            "/api/v1/leagues/32/draft-room/picks",
            json={"player_id": "00-QB2"},
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["current_pick"]["current_team_id"], 60)

    def test_draft_completion_persists_after_final_pick(self):
        self.seed_two_team_league(
            league_id=33,
            draft_type="linear",
            draft_rounds=1,
        )
        self.authenticate_as(COMMISSIONER_ID)
        self.client.post("/api/v1/leagues/33/draft/launch")
        self.client.post(
            "/api/v1/leagues/33/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.authenticate_as(MEMBER_ID)
        complete = self.client.post(
            "/api/v1/leagues/33/draft-room/picks",
            json={"player_id": "00-QB2"},
        )

        self.assertEqual(complete.status_code, 200)
        self.assertEqual(complete.json()["draft_status"], "complete")
        self.assertTrue(complete.json()["current_pick"]["is_complete"])

        refreshed = self.client.get("/api/v1/leagues/33/draft-room")
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(refreshed.json()["draft_status"], "complete")
        self.assertEqual(len(refreshed.json()["picks"]), 2)

    def test_commissioner_can_end_shared_league_draft(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch_response.json()["draft_session_id"]
        self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )

        response = self.client.post("/api/v1/leagues/19/draft-room/complete")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["draft_status"], "complete")
        self.assertEqual(response.json()["session_status"], "complete")
        self.assertTrue(response.json()["current_pick"]["is_complete"])
        self.assertEqual(len(response.json()["picks"]), 1)

        session = self.database.get(DraftSession, session_id)
        league = self.database.get(FantasyLeague, 19)
        self.assertEqual(session.status, "complete")
        self.assertEqual(league.draft_status, "complete")
        self.assertEqual(league.status, "active")
        self.assertEqual(league.active_draft_session_id, session_id)

        completed_state = self.client.get("/api/v1/leagues/19/draft")
        self.assertEqual(completed_state.status_code, 200)
        self.assertEqual(completed_state.json()["draft_status"], "complete")
        self.assertEqual(
            completed_state.json()["draft_session_id"],
            session_id,
        )

        next_draft = self.client.post("/api/v1/leagues/19/draft/launch")
        self.assertEqual(next_draft.status_code, 409)
        self.assertIn("complete", next_draft.json()["detail"])
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(FantasyRosterPlayer)
            ),
            1,
        )

    def test_commissioner_can_delete_shared_league_draft(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch_response.json()["draft_session_id"]
        self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )
        self.database.add(
            LeagueSeason(league_id=19, season=2026, status="preseason")
        )
        self.database.add(
            FantasyTeamSeason(
                league_id=19,
                season=2026,
                team_id=32,
                faab_remaining=0,
                waiver_priority=1,
            )
        )
        self.database.commit()

        response = self.client.delete("/api/v1/leagues/19/draft-room")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["league_id"], 19)
        self.assertEqual(response.json()["deleted_draft_session_id"], session_id)
        self.assertEqual(response.json()["deleted_picks"], 1)
        self.assertEqual(response.json()["deleted_roster_rows"], 1)
        self.assertEqual(response.json()["draft_status"], "unscheduled")
        self.assertIsNone(self.database.get(DraftSession, session_id))
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(DraftPick)
            ),
            0,
        )
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(FantasyRosterPlayer)
            ),
            0,
        )
        self.assertEqual(
            self.database.scalar(select(func.count()).select_from(LeagueSeason)),
            0,
        )
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(FantasyTeamSeason)
            ),
            0,
        )
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(LeagueTransaction)
            ),
            0,
        )
        league = self.database.get(FantasyLeague, 19)
        self.assertEqual(league.status, "active")
        self.assertEqual(league.draft_status, "unscheduled")
        self.assertFalse(league.draft_order_locked)

    def test_legacy_session_delete_resets_native_league_draft(self):
        self.authenticate_as(COMMISSIONER_ID)
        launch_response = self.client.post("/api/v1/leagues/19/draft/launch")
        session_id = launch_response.json()["draft_session_id"]
        self.client.post(
            "/api/v1/leagues/19/draft-room/picks",
            json={"player_id": "00-QB1"},
        )

        response = self.client.delete(f"/api/v1/draft/sessions/{session_id}")

        self.assertEqual(response.status_code, 204)
        self.assertIsNone(self.database.get(DraftSession, session_id))
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(DraftPick)
            ),
            0,
        )
        self.assertEqual(
            self.database.scalar(
                select(func.count()).select_from(FantasyRosterPlayer)
            ),
            0,
        )
        league = self.database.get(FantasyLeague, 19)
        self.assertEqual(league.status, "active")
        self.assertEqual(league.draft_status, "unscheduled")
        self.assertFalse(league.draft_order_locked)

    def test_member_can_create_commissioner_request(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/requests",
            json={
                "request_type": "draft",
                "title": "Move draft time",
                "message": "Can we move the draft one hour later?",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "open")
        self.assertEqual(response.json()["user_id"], str(MEMBER_ID))

        request = self.database.get(
            LeagueCommissionerRequest,
            response.json()["id"],
        )
        self.assertIsNotNone(request)
        self.assertEqual(request.request_type, "draft")

    def test_commissioner_can_resolve_member_request(self):
        self.database.add(
            LeagueCommissionerRequest(
                league_id=19,
                user_id=MEMBER_ID,
                request_type="waiver",
                title="Review waiver setting",
                message="Please change waivers.",
            )
        )
        self.database.commit()

        self.authenticate_as(COMMISSIONER_ID)
        list_response = self.client.get(
            "/api/v1/leagues/19/requests",
        )
        request_id = list_response.json()[0]["id"]

        response = self.client.patch(
            f"/api/v1/leagues/19/requests/{request_id}",
            json={
                "status": "approved",
                "commissioner_response": "Approved.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "approved")
        self.assertEqual(
            response.json()["resolved_by_user_id"],
            str(COMMISSIONER_ID),
        )

    def test_member_cannot_resolve_commissioner_request(self):
        self.database.add(
            LeagueCommissionerRequest(
                league_id=19,
                user_id=MEMBER_ID,
                request_type="settings",
                title="Change rule",
                message="Please change a rule.",
            )
        )
        self.database.commit()

        self.authenticate_as(MEMBER_ID)
        response = self.client.patch(
            "/api/v1/leagues/19/requests/1",
            json={
                "status": "approved",
                "commissioner_response": "Approved.",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_my_team_returns_correct_owned_team(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.get("/api/v1/leagues/19/my-team")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["team"]["id"], 33)
        self.assertEqual(
            response.json()["team"]["name"],
            "Fantasy IQ Test Team",
        )

    def test_my_team_does_not_return_another_users_team(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.get("/api/v1/leagues/19/my-team")

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.json()["team"]["id"], 32)

    def test_members_endpoint_returns_owned_teams(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.get("/api/v1/leagues/19/members")

        self.assertEqual(response.status_code, 200)
        members = response.json()
        self.assertEqual(len(members), 2)
        team_names = {item["team_name"] for item in members}
        self.assertEqual(
            team_names,
            {"Joey's Team", "Fantasy IQ Test Team"},
        )

    def test_members_endpoint_includes_ownerless_teams_for_draft_order(self):
        self.database.add(
            FantasyTeam(
                id=90,
                league_id=19,
                name="CPU Team",
                owner_name="No manager",
                draft_position=None,
                user_id=None,
            )
        )
        self.database.commit()
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.get("/api/v1/leagues/19/members")

        self.assertEqual(response.status_code, 200)
        ownerless = next(
            item for item in response.json() if item["team_id"] == 90
        )
        self.assertIsNone(ownerless["user_id"])
        self.assertEqual(ownerless["team_name"], "CPU Team")
        self.assertIsNone(ownerless["draft_position"])

    def test_commissioner_can_drag_update_draft_order(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.patch(
            "/api/v1/leagues/19/draft-order",
            json={
                "teams": [
                    {
                        "team_id": 32,
                        "draft_position": 2,
                    },
                    {
                        "team_id": 33,
                        "draft_position": 1,
                    },
                ],
            },
        )

        self.assertEqual(response.status_code, 200)
        returned_positions = {
            member["team_id"]: member["draft_position"]
            for member in response.json()
        }
        self.assertEqual(returned_positions[32], 2)
        self.assertEqual(returned_positions[33], 1)
        self.assertEqual(
            self.database.get(FantasyTeam, 32).draft_position,
            2,
        )
        self.assertEqual(
            self.database.get(FantasyTeam, 33).draft_position,
            1,
        )

    def test_member_cannot_update_draft_order(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.patch(
            "/api/v1/leagues/19/draft-order",
            json={
                "teams": [
                    {
                        "team_id": 32,
                        "draft_position": 2,
                    },
                    {
                        "team_id": 33,
                        "draft_position": 1,
                    },
                ],
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_commissioner_can_create_invitation(self):
        self.authenticate_as(COMMISSIONER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["league_id"], 19)
        self.assertTrue(response.json()["temporary_token_visible"])
        self.assertTrue(response.json()["token"])
        self.assertIn("/join/", response.json()["invite_url"])
        self.assertEqual(
            response.json()["email_delivery_status"],
            "not_attempted",
        )
        invite_notice = self.database.scalar(
            select(LeagueNotification).where(
                LeagueNotification.user_id == INVITED_ID,
                LeagueNotification.notification_type == "league_invite",
            )
        )
        self.assertIsNotNone(invite_notice)

    def test_invitation_preview_is_public(self):
        self.authenticate_as(COMMISSIONER_ID)
        invite_response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )
        token = invite_response.json()["token"]
        app.dependency_overrides.pop(get_current_user, None)

        response = self.client.get(f"/api/v1/league-invitations/{token}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["league_id"], 19)
        self.assertEqual(response.json()["league_name"], "League 19")
        self.assertEqual(response.json()["invited_email"], "invited@example.com")
        spots = response.json()["spots"]
        self.assertEqual(len(spots), 10)
        self.assertFalse(spots[0]["is_available"])
        self.assertFalse(spots[1]["is_available"])
        self.assertTrue(spots[2]["is_available"])

    def test_member_cannot_create_invitation(self):
        self.authenticate_as(MEMBER_ID)

        response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )

        self.assertEqual(response.status_code, 403)

    def test_correct_user_can_accept_invitation_and_membership_is_created(self):
        self.authenticate_as(COMMISSIONER_ID)
        invite_response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )
        token = invite_response.json()["token"]

        self.authenticate_as(INVITED_ID)
        accept_response = self.client.post(
            f"/api/v1/league-invitations/{token}/accept",
            json={
                "team_name": "Invited Manager FC",
                "favorite_nfl_team": "BUF",
            },
        )

        self.assertEqual(accept_response.status_code, 200)
        self.assertEqual(accept_response.json()["league_id"], 19)
        self.assertEqual(accept_response.json()["status"], "active")
        self.assertEqual(
            accept_response.json()["team_name"],
            "Invited Manager FC",
        )
        self.assertIsNone(accept_response.json()["draft_position"])
        self.assertEqual(
            accept_response.json()["favorite_nfl_team"],
            "BUF",
        )

        membership = self.database.scalar(
            select(LeagueMembership).where(
                LeagueMembership.league_id == 19,
                LeagueMembership.user_id == INVITED_ID,
            )
        )
        self.assertIsNotNone(membership)
        self.assertEqual(membership.status, "active")

        team = self.database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == 19,
                FantasyTeam.user_id == INVITED_ID,
            )
        )
        self.assertIsNotNone(team)
        self.assertEqual(team.name, "Invited Manager FC")
        self.assertIsNone(team.draft_position)

    def test_invited_user_does_not_claim_requested_league_spot(self):
        self.authenticate_as(COMMISSIONER_ID)
        invite_response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )
        token = invite_response.json()["token"]

        self.authenticate_as(INVITED_ID)
        accept_response = self.client.post(
            f"/api/v1/league-invitations/{token}/accept",
            json={
                "team_name": "Taken Spot Attempt",
                "draft_position": 1,
                "favorite_nfl_team": "BUF",
            },
        )

        self.assertEqual(accept_response.status_code, 200)
        self.assertIsNone(accept_response.json()["draft_position"])

    def test_wrong_email_user_cannot_accept_invitation(self):
        self.authenticate_as(COMMISSIONER_ID)
        invite_response = self.client.post(
            "/api/v1/leagues/19/invitations",
            json={"email": "invited@example.com", "send_email": False},
        )
        token = invite_response.json()["token"]

        self.authenticate_as(OUTSIDER_ID)
        accept_response = self.client.post(
            f"/api/v1/league-invitations/{token}/accept"
        )

        self.assertEqual(accept_response.status_code, 403)

    def test_commissioner_team_backfill_leaves_draft_order_unassigned(self):
        league = FantasyLeague(
            id=30,
            name="Needs Commissioner Spot",
            provider="fantasy_iq",
            season=2026,
            team_count=10,
            scoring_format="ppr",
            commissioner_user_id=MEMBER_ID,
        )
        self.database.add_all(
            [
                league,
                LeagueMembership(
                    league_id=30,
                    user_id=MEMBER_ID,
                    role="commissioner",
                    status="active",
                ),
                FantasyTeam(
                    id=50,
                    league_id=30,
                    name="Wrong Spot One",
                    draft_position=1,
                    user_id=OUTSIDER_ID,
                    owner_name="Outsider",
                ),
            ]
        )
        self.database.commit()

        plan = collect_commissioner_spot_plan(
            database=self.database,
        )
        self.assertEqual(
            [item.league_id for item in plan],
            [30],
        )

        execute_commissioner_spot_plan(
            database=self.database,
            plan=plan,
        )

        commissioner_team = self.database.scalar(
            select(FantasyTeam).where(
                FantasyTeam.league_id == 30,
                FantasyTeam.user_id == MEMBER_ID,
            )
        )
        displaced_team = self.database.get(
            FantasyTeam,
            50,
        )

        self.assertIsNotNone(commissioner_team)
        self.assertIsNone(commissioner_team.draft_position)
        self.assertEqual(displaced_team.draft_position, 1)

    def test_cleanup_preserves_league_19_and_core_data(self):
        plan = collect_cleanup_plan(
            database=self.database,
            keep_league_id=19,
        )

        self.assertNotIn(19, plan.league_ids)
        self.assertIn(20, plan.league_ids)

        execute_cleanup_plan(
            database=self.database,
            plan=plan,
        )

        self.assertIsNotNone(
            self.database.get(FantasyLeague, 19)
        )
        self.assertIsNone(
            self.database.get(FantasyLeague, 20)
        )
        self.assertIsNotNone(
            self.database.get(Player, "00-QB1")
        )
        self.assertEqual(
            self.database.scalar(
                select(PlayerProjection2026).where(
                    PlayerProjection2026.player_id == "00-QB1"
                )
            ).projected_ppg,
            20.0,
        )


if __name__ == "__main__":
    unittest.main()
