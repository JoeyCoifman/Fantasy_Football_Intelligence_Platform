"""Main router for Version 1 of the API."""

from fastapi import APIRouter

from api.routes.fantasy_team import router as fantasy_team_router
from api.routes.games import router as games_router
from api.routes.leaders import router as leaders_router
from api.routes.players import router as players_router
from api.routes.teams import router as teams_router
from api.routes.weekly_stats import router as weekly_stats_router


api_router = APIRouter()

api_router.include_router(fantasy_team_router)
api_router.include_router(teams_router)
api_router.include_router(players_router)
api_router.include_router(games_router)
api_router.include_router(weekly_stats_router)
api_router.include_router(leaders_router)
