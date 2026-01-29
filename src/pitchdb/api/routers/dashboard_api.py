"""Dashboard API routes for API key management and usage stats."""

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.api.auth import hash_key
from pitchdb.api.session import get_current_user
from pitchdb.database import get_session
from pitchdb.models import ApiKey, ApiUsage, User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# --- Schemas ---


class ApiKeyCreate(BaseModel):
    label: str | None = None


class ApiKeyResponse(BaseModel):
    id: int
    label: str | None
    created_at: datetime
    last_used_at: datetime | None
    is_active: bool

    model_config = {"from_attributes": True}


class ApiKeyCreatedResponse(BaseModel):
    id: int
    key: str  # Only returned once at creation
    label: str | None


class UsageStats(BaseModel):
    total_requests: int
    requests_24h: int
    requests_7d: int
    requests_30d: int


class EndpointUsage(BaseModel):
    endpoint: str
    method: str
    count: int
    avg_response_time_ms: float | None


class DailyUsage(BaseModel):
    date: str
    count: int


class DetailedUsage(BaseModel):
    stats: UsageStats
    by_endpoint: list[EndpointUsage]
    daily: list[DailyUsage]


# --- API Key Management ---


@router.get("/api-keys", response_model=list[ApiKeyResponse])
async def list_api_keys(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all API keys for the current user."""
    result = await session.execute(
        select(ApiKey)
        .where(ApiKey.user_id == user.id)
        .order_by(ApiKey.created_at.desc())
    )
    return result.scalars().all()


@router.post("/api-keys", response_model=ApiKeyCreatedResponse)
async def create_api_key(
    data: ApiKeyCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a new API key for the current user."""
    # Generate a random API key
    raw_key = f"pk_{secrets.token_hex(24)}"
    key_hash = hash_key(raw_key)

    api_key = ApiKey(
        key_hash=key_hash,
        label=data.label,
        user_id=user.id,
    )
    session.add(api_key)
    await session.commit()
    await session.refresh(api_key)

    return ApiKeyCreatedResponse(
        id=api_key.id,
        key=raw_key,  # Only returned once!
        label=api_key.label,
    )


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(
    key_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Revoke (deactivate) an API key."""
    result = await session.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    api_key.is_active = False
    await session.commit()

    return {"status": "revoked"}


# --- Usage Stats ---


async def get_usage_stats(
    session: AsyncSession,
    api_key_ids: list[int],
) -> UsageStats:
    """Get usage statistics for a set of API keys."""
    if not api_key_ids:
        return UsageStats(
            total_requests=0, requests_24h=0, requests_7d=0, requests_30d=0
        )

    now = datetime.now(timezone.utc)

    # Total requests
    total_result = await session.execute(
        select(func.count()).select_from(ApiUsage).where(ApiUsage.api_key_id.in_(api_key_ids))
    )
    total = total_result.scalar() or 0

    # Last 24 hours
    result_24h = await session.execute(
        select(func.count())
        .select_from(ApiUsage)
        .where(
            ApiUsage.api_key_id.in_(api_key_ids),
            ApiUsage.created_at >= now - timedelta(hours=24),
        )
    )
    requests_24h = result_24h.scalar() or 0

    # Last 7 days
    result_7d = await session.execute(
        select(func.count())
        .select_from(ApiUsage)
        .where(
            ApiUsage.api_key_id.in_(api_key_ids),
            ApiUsage.created_at >= now - timedelta(days=7),
        )
    )
    requests_7d = result_7d.scalar() or 0

    # Last 30 days
    result_30d = await session.execute(
        select(func.count())
        .select_from(ApiUsage)
        .where(
            ApiUsage.api_key_id.in_(api_key_ids),
            ApiUsage.created_at >= now - timedelta(days=30),
        )
    )
    requests_30d = result_30d.scalar() or 0

    return UsageStats(
        total_requests=total,
        requests_24h=requests_24h,
        requests_7d=requests_7d,
        requests_30d=requests_30d,
    )


async def get_endpoint_breakdown(
    session: AsyncSession,
    api_key_ids: list[int],
    days: int = 30,
) -> list[EndpointUsage]:
    """Get request counts by endpoint for a set of API keys."""
    if not api_key_ids:
        return []

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    result = await session.execute(
        select(
            ApiUsage.endpoint,
            ApiUsage.method,
            func.count().label("count"),
            func.avg(ApiUsage.response_time_ms).label("avg_response_time_ms"),
        )
        .where(
            ApiUsage.api_key_id.in_(api_key_ids),
            ApiUsage.created_at >= cutoff,
        )
        .group_by(ApiUsage.endpoint, ApiUsage.method)
        .order_by(func.count().desc())
    )

    return [
        EndpointUsage(
            endpoint=row.endpoint,
            method=row.method,
            count=row.count,
            avg_response_time_ms=float(row.avg_response_time_ms) if row.avg_response_time_ms else None,
        )
        for row in result.all()
    ]


async def get_daily_usage(
    session: AsyncSession,
    api_key_ids: list[int],
    days: int = 30,
) -> list[DailyUsage]:
    """Get daily request counts for a set of API keys."""
    if not api_key_ids:
        return []

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    result = await session.execute(
        select(
            func.date(ApiUsage.created_at).label("date"),
            func.count().label("count"),
        )
        .where(
            ApiUsage.api_key_id.in_(api_key_ids),
            ApiUsage.created_at >= cutoff,
        )
        .group_by(func.date(ApiUsage.created_at))
        .order_by(func.date(ApiUsage.created_at))
    )

    return [
        DailyUsage(date=str(row.date), count=row.count)
        for row in result.all()
    ]


@router.get("/usage", response_model=DetailedUsage)
async def get_usage(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get usage stats for all of the current user's API keys."""
    # Get all user's API key IDs
    result = await session.execute(
        select(ApiKey.id).where(ApiKey.user_id == user.id)
    )
    api_key_ids = [row[0] for row in result.all()]

    stats = await get_usage_stats(session, api_key_ids)
    by_endpoint = await get_endpoint_breakdown(session, api_key_ids)
    daily = await get_daily_usage(session, api_key_ids)

    return DetailedUsage(stats=stats, by_endpoint=by_endpoint, daily=daily)


@router.get("/usage/{key_id}", response_model=DetailedUsage)
async def get_key_usage(
    key_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get detailed usage stats for a specific API key."""
    # Verify the key belongs to the user
    result = await session.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    stats = await get_usage_stats(session, [key_id])
    by_endpoint = await get_endpoint_breakdown(session, [key_id])
    daily = await get_daily_usage(session, [key_id])

    return DetailedUsage(stats=stats, by_endpoint=by_endpoint, daily=daily)
