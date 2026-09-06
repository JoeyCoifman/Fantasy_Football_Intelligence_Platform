"""Main FastAPI application."""

from fastapi import FastAPI
from fastapi import Request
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
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "https://fantasyintelligenceplatform.com",
        "https://www.fantasyintelligenceplatform.com",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Apply baseline browser hardening to every API response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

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
