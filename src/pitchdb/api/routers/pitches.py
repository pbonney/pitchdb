"""Pitch query endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.api.auth import require_api_key
from pitchdb.api.schemas import PaginatedPitches, PitchResponse
from pitchdb.database import get_session
from pitchdb.models import Game, Pitch

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])


@router.get("/pitches", response_model=PaginatedPitches)
async def query_pitches(
    session: AsyncSession = Depends(get_session),
    pitcher_id: int | None = Query(None),
    batter_id: int | None = Query(None),
    game_pk: int | None = Query(None),
    pitch_type: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    min_speed: float | None = Query(None),
    max_speed: float | None = Query(None),
    min_spin_rate: float | None = Query(None),
    max_spin_rate: float | None = Query(None),
    is_swing: bool | None = Query(None),
    is_whiff: bool | None = Query(None),
    is_in_play: bool | None = Query(None),
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    query = select(Pitch)
    count_query = select(func.count()).select_from(Pitch)

    # Apply filters
    filters = []
    if pitcher_id is not None:
        filters.append(Pitch.pitcher_id == pitcher_id)
    if batter_id is not None:
        filters.append(Pitch.batter_id == batter_id)
    if game_pk is not None:
        filters.append(Pitch.game_pk == game_pk)
    if pitch_type is not None:
        filters.append(Pitch.pitch_type == pitch_type)
    if min_speed is not None:
        filters.append(Pitch.start_speed >= min_speed)
    if max_speed is not None:
        filters.append(Pitch.start_speed <= max_speed)
    if min_spin_rate is not None:
        filters.append(Pitch.spin_rate >= min_spin_rate)
    if max_spin_rate is not None:
        filters.append(Pitch.spin_rate <= max_spin_rate)
    if is_swing is not None:
        filters.append(Pitch.is_swing == is_swing)
    if is_whiff is not None:
        filters.append(Pitch.is_whiff == is_whiff)
    if is_in_play is not None:
        filters.append(Pitch.is_in_play == is_in_play)

    # Date filters require join to games
    if date_from is not None or date_to is not None:
        query = query.join(Game, Pitch.game_pk == Game.game_pk)
        count_query = count_query.join(Game, Pitch.game_pk == Game.game_pk)
        if date_from is not None:
            filters.append(Game.game_date >= date_from)
        if date_to is not None:
            filters.append(Game.game_date <= date_to)

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    # Get total count
    total_result = await session.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(Pitch.game_pk, Pitch.at_bat_index, Pitch.pitch_number)
    query = query.limit(limit).offset(offset)
    result = await session.execute(query)
    pitches = result.scalars().all()

    return PaginatedPitches(
        total=total,
        limit=limit,
        offset=offset,
        data=[PitchResponse.model_validate(p) for p in pitches],
    )
