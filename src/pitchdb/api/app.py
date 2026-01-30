"""FastAPI application factory."""

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from pitchdb.api.middleware import UsageTrackingMiddleware
from pitchdb.api.routers import auth, dashboard_api, games, health, pitches, players
from pitchdb.config import settings
from pitchdb.web import router as web_router


def create_app() -> FastAPI:
    if not settings.session_secret:
        raise ValueError(
            "SESSION_SECRET environment variable is required. "
            'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
        )

    app = FastAPI(
        title="pitchdb",
        description="Open-source baseball pitch data API backed by Statcast data",
        version="0.1.0",
    )

    # Session middleware for OAuth state (required by authlib)
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
    )

    # Usage tracking middleware
    app.add_middleware(UsageTrackingMiddleware)

    # Health check (no auth required)
    app.include_router(health.router)

    # Data API routers (require API key)
    app.include_router(pitches.router)
    app.include_router(games.router)
    app.include_router(players.router)

    # Auth routers (OAuth login/callback/logout)
    app.include_router(auth.router)

    # Dashboard API (requires session auth)
    app.include_router(dashboard_api.router)

    # Web pages (login, dashboard)
    app.include_router(web_router)

    return app
