"""Main router for Version 1 of the API."""

from fastapi import APIRouter

from api.routes.draft_assistant import router as draft_assistant_router
from api.routes.fantasy_team import router as fantasy_team_router
from api.routes.games import router as games_router
from api.routes.leaders import router as leaders_router
from api.routes.league_invitations import router as league_invitations_router
from api.routes.league_draft_room import router as league_draft_room_router
from api.routes.news import router as news_router
from api.routes.players import router as players_router
from api.routes.teams import router as teams_router
from api.routes.weekly_stats import router as weekly_stats_router
from api.routes import league_settings
from api.routes.draft_simulator import router as draft_simulator_router
from api.routes.context_engine import router as context_engine_router
from api.routes.ai_advisor import router as ai_advisor_router
from api.routes.auth import router as auth_router
from api.routes.league_season import router as league_season_router
from api.routes.weekly_projections import router as weekly_projections_router



api_router = APIRouter()

api_router.include_router(draft_assistant_router)
api_router.include_router(fantasy_team_router)
api_router.include_router(teams_router)
api_router.include_router(players_router)
api_router.include_router(games_router)
api_router.include_router(weekly_stats_router)
api_router.include_router(leaders_router)
api_router.include_router(news_router)
api_router.include_router(league_settings.router)
api_router.include_router(league_invitations_router)
api_router.include_router(league_draft_room_router)
api_router.include_router(draft_simulator_router)
api_router.include_router(context_engine_router)
api_router.include_router(ai_advisor_router)
api_router.include_router(auth_router)
api_router.include_router(league_season_router)
api_router.include_router(weekly_projections_router)
