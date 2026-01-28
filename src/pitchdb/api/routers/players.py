"""Player lookup endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.api.auth import require_api_key
from pitchdb.api.schemas import (
    PaginatedPitches,
    PaginatedPlayers,
    PitchResponse,
    PlayerResponse,
)
from pitchdb.database import get_session
from pitchdb.models import Pitch, Player

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])


@router.get("/players", response_model=PaginatedPlayers)
async def search_players(
    session: AsyncSession = Depends(get_session),
    name: str | None = Query(None, description="Search by name (partial match)"),
    position: str | None = Query(None),
    pitch_hand: str | None = Query(None),
    bat_side: str | None = Query(None),
    active: bool | None = Query(None),
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    query = select(Player)
    count_query = select(func.count()).select_from(Player)

    filters = []
    if name is not None:
        pattern = f"%{name}%"
        filters.append(
            or_(
                Player.full_name.ilike(pattern),
                Player.last_name.ilike(pattern),
                Player.first_name.ilike(pattern),
            )
        )
    if position is not None:
        filters.append(Player.primary_position == position)
    if pitch_hand is not None:
        filters.append(Player.pitch_hand == pitch_hand)
    if bat_side is not None:
        filters.append(Player.bat_side == bat_side)
    if active is not None:
        filters.append(Player.active == active)

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    total_result = await session.execute(count_query)
    total = total_result.scalar()

    query = query.order_by(Player.full_name).limit(limit).offset(offset)
    result = await session.execute(query)
    players = result.scalars().all()

    return PaginatedPlayers(
        total=total,
        limit=limit,
        offset=offset,
        data=[PlayerResponse.model_validate(p) for p in players],
    )


@router.get("/players/{player_id}", response_model=PlayerResponse)
async def get_player(
    player_id: int,
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Player).where(Player.player_id == player_id)
    )
    player = result.scalar_one_or_none()
    if player is None:
        raise HTTPException(status_code=404, detail="Player not found")
    return PlayerResponse.model_validate(player)


@router.get("/players/{player_id}/pitches", response_model=PaginatedPitches)
async def get_player_pitches(
    player_id: int,
    session: AsyncSession = Depends(get_session),
    role: str = Query("pitcher", description="'pitcher' or 'batter'"),
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    # Verify player exists
    player_result = await session.execute(
        select(Player).where(Player.player_id == player_id)
    )
    if player_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Player not found")

    if role == "pitcher":
        filter_col = Pitch.pitcher_id
    elif role == "batter":
        filter_col = Pitch.batter_id
    else:
        raise HTTPException(status_code=400, detail="role must be 'pitcher' or 'batter'")

    count_query = (
        select(func.count()).select_from(Pitch).where(filter_col == player_id)
    )
    total_result = await session.execute(count_query)
    total = total_result.scalar()

    query = (
        select(Pitch)
        .where(filter_col == player_id)
        .order_by(Pitch.game_pk, Pitch.at_bat_index, Pitch.pitch_number)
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
