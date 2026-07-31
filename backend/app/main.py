"""Main FastAPI application."""

from fastapi import FastAPI

from api.router import api_router


app = FastAPI(
    title="NFL Fantasy Football Intelligence Platform API",
    description=(
        "Backend API for NFL player data, fantasy statistics, "
        "rankings, projections, and decision-support tools."
    ),
    version="0.1.0",
)

app.include_router(
    api_router,
    prefix="/api/v1",
)


@app.get("/")
def read_root() -> dict[str, str]:
    """Return a basic application message."""
    return {
        "message": "NFL Fantasy Football Intelligence Platform API is running"
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the current API health status."""
    return {"status": "healthy"}