"""JWT session management for web dashboard."""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.config import settings
from pitchdb.database import get_session
from pitchdb.models import User

COOKIE_NAME = "pitchdb_session"
CSRF_COOKIE_NAME = "pitchdb_csrf"


def create_session_token(user_id: int) -> str:
    """Create a JWT session token for a user."""
    payload = {
        "sub": str(user_id),
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc)
        + timedelta(hours=settings.session_expire_hours),
    }
    return jwt.encode(payload, settings.session_secret, algorithm="HS256")


def decode_session_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT session token."""
    try:
        payload = jwt.decode(token, settings.session_secret, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def set_session_cookie(response: Response, user_id: int) -> str:
    """Set session cookie and CSRF cookie on response. Returns CSRF token."""
    token = create_session_token(user_id)
    is_secure = settings.base_url.startswith("https")

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        max_age=settings.session_expire_hours * 3600,
    )

    # CSRF token (double-submit cookie pattern)
    import secrets

    csrf_token = secrets.token_hex(32)
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # Must be readable by JS
        secure=is_secure,
        samesite="lax",
        max_age=settings.session_expire_hours * 3600,
    )
    return csrf_token


def clear_session_cookie(response: Response) -> None:
    """Clear session and CSRF cookies."""
    response.delete_cookie(key=COOKIE_NAME)
    response.delete_cookie(key=CSRF_COOKIE_NAME)


def get_session_user_id(request: Request) -> int | None:
    """Extract user ID from session cookie if valid."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None

    payload = decode_session_token(token)
    if not payload:
        return None

    try:
        return int(payload["sub"])
    except (KeyError, ValueError):
        return None


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User:
    """Dependency to get current authenticated user. Raises 401 if not authenticated."""
    user_id = get_session_user_id(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    result = await session.execute(
        select(User).where(User.id == user_id, User.is_active == True)  # noqa: E712
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return user


async def get_optional_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User | None:
    """Dependency to get current user if authenticated, None otherwise."""
    user_id = get_session_user_id(request)
    if user_id is None:
        return None

    result = await session.execute(
        select(User).where(User.id == user_id, User.is_active == True)  # noqa: E712
    )
    return result.scalar_one_or_none()


def verify_csrf(request: Request) -> None:
    """Verify CSRF token for state-changing requests."""
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get("X-CSRF-Token")

    if not cookie_token or not header_token:
        raise HTTPException(status_code=403, detail="CSRF token missing")

    if cookie_token != header_token:
        raise HTTPException(status_code=403, detail="CSRF token mismatch")
