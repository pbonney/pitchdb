"""Game query endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.api.auth import require_api_key
from pitchdb.api.schemas import (
    GameResponse,
    PaginatedGames,
    PaginatedPitches,
    PitchResponse,
    StatusResponse,
)
from pitchdb.database import get_session
from pitchdb.models import Game, Pitch

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])


@router.get("/games", response_model=PaginatedGames)
async def query_games(
    session: AsyncSession = Depends(get_session),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    team_id: int | None = Query(None),
    game_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    query = select(Game)
    count_query = select(func.count()).select_from(Game)

    filters = []
    if date_from is not None:
        filters.append(Game.game_date >= date_from)
    if date_to is not None:
        filters.append(Game.game_date <= date_to)
    if team_id is not None:
        filters.append((Game.home_team_id == team_id) | (Game.away_team_id == team_id))
    if game_type is not None:
        filters.append(Game.game_type == game_type)

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    total_result = await session.execute(count_query)
    total = total_result.scalar()

    query = query.order_by(Game.game_date.desc()).limit(limit).offset(offset)
    result = await session.execute(query)
    games = result.scalars().all()

    return PaginatedGames(
        total=total,
        limit=limit,
        offset=offset,
        data=[GameResponse.model_validate(g) for g in games],
    )


@router.get("/games/{game_pk}", response_model=GameResponse)
async def get_game(
    game_pk: int,
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(Game).where(Game.game_pk == game_pk))
    game = result.scalar_one_or_none()
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found")
    return GameResponse.model_validate(game)


@router.get("/games/{game_pk}/pitches", response_model=PaginatedPitches)
async def get_game_pitches(
    game_pk: int,
    session: AsyncSession = Depends(get_session),
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    # Verify game exists
    game_result = await session.execute(select(Game).where(Game.game_pk == game_pk))
    if game_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Game not found")

    count_query = (
        select(func.count()).select_from(Pitch).where(Pitch.game_pk == game_pk)
    )
    total_result = await session.execute(count_query)
    total = total_result.scalar()

    query = (
        select(Pitch)
        .where(Pitch.game_pk == game_pk)
        .order_by(Pitch.at_bat_index, Pitch.pitch_number)
        .limit(limit)
        .offset(offset)
    )
    result = await session.execute(query)
    pitches = result.scalars().all()

    return PaginatedPitches(
        total=total,
        limit=limit,
        offset=offset,
        data=[PitchResponse.model_validate(p) for p in pitches],
    )


@router.get("/status", response_model=StatusResponse)
async def get_status(
    session: AsyncSession = Depends(get_session),
):
    total_games = (
        await session.execute(select(func.count()).select_from(Game))
    ).scalar()
    total_pitches = (
        await session.execute(select(func.count()).select_from(Pitch))
    ).scalar()
    games_ingested = (
        await session.execute(
            select(func.count()).select_from(Game).where(Game.pitches_ingested == True)  # noqa: E712
        )
    ).scalar()
    games_not_ingested = total_games - games_ingested

    latest = (await session.execute(select(func.max(Game.game_date)))).scalar()
    oldest = (await session.execute(select(func.min(Game.game_date)))).scalar()

    return StatusResponse(
        total_games=total_games,
        total_pitches=total_pitches,
        games_ingested=games_ingested,
        games_not_ingested=games_not_ingested,
        latest_game_date=latest,
        oldest_game_date=oldest,
    )
