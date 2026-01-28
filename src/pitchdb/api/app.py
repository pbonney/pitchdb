"""FastAPI application factory."""

from fastapi import FastAPI

from pitchdb.api.routers import games, health, pitches, players


def create_app() -> FastAPI:
    app = FastAPI(
        title="pitchdb",
        description="Open-source baseball pitch data API backed by Statcast data",
        version="0.1.0",
    )

    app.include_router(health.router)
    app.include_router(pitches.router)
    app.include_router(games.router)
    app.include_router(players.router)

    return app
