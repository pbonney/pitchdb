"""API key authentication dependency."""

import hashlib

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from pitchdb.database import get_session
from pitchdb.models import ApiKey

api_key_header = APIKeyHeader(name="X-API-Key")


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def require_api_key(
    request: Request,
    api_key: str = Security(api_key_header),
    session: AsyncSession = Depends(get_session),
) -> str:
    """Validate API key and update last_used_at. Returns the key hash."""
    key_hash = hash_key(api_key)
    result = await session.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)  # noqa: E712
    )
    db_key = result.scalar_one_or_none()
    if db_key is None:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")

    # Store api_key_id in request state for usage tracking middleware
    request.state.api_key_id = db_key.id

    # Update last_used_at
    await session.execute(
        update(ApiKey).where(ApiKey.id == db_key.id).values(last_used_at=func.now())
    )
    await session.commit()
    return key_hash
