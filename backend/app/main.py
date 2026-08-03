"""Main FastAPI application."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.router import api_router
from api.routes import system, trade_analyzer


app = FastAPI(
    title="NFL Fantasy Football Intelligence Platform API",
    description=(
        "Backend API for NFL player data, fantasy statistics, "
        "rankings, projections, and decision-support tools."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Existing grouped API routes, such as players, teams, games, and analytics.
app.include_router(
    api_router,
    prefix="/api/v1",
)

# Routes not currently included inside api_router.
app.include_router(
    system.router,
    prefix="/api/v1",
)

app.include_router(
    trade_analyzer.router,
    prefix="/api/v1",
)


@app.get("/")
def read_root() -> dict[str, str]:
    """Return a basic application message."""
    return {
        "message": (
            "NFL Fantasy Football Intelligence "
            "Platform API is running"
        )
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the current API health status."""
    return {"status": "healthy"}