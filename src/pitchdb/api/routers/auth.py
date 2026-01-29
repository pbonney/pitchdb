"""OAuth authentication routes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from pitchdb.api.oauth import get_google_client, get_microsoft_client
from pitchdb.api.session import clear_session_cookie, set_session_cookie
from pitchdb.config import settings
from pitchdb.database import get_session
from pitchdb.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


async def get_or_create_user(
    session: AsyncSession,
    email: str,
    name: str | None,
    picture_url: str | None,
    oauth_provider: str,
    oauth_sub: str,
) -> User:
    """Get existing user or create new one from OAuth data."""
    # Try to find by oauth_provider + oauth_sub first
    result = await session.execute(
        select(User).where(
            User.oauth_provider == oauth_provider,
            User.oauth_sub == oauth_sub,
        )
    )
    user = result.scalar_one_or_none()

    if user:
        # Update last login and any changed profile info
        await session.execute(
            update(User)
            .where(User.id == user.id)
            .values(
                last_login_at=func.now(),
                name=name or user.name,
                picture_url=picture_url or user.picture_url,
            )
        )
        await session.commit()
        await session.refresh(user)
        return user

    # Check if email exists with different provider
    result = await session.execute(select(User).where(User.email == email))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Email already registered with {existing.oauth_provider}",
        )

    # Create new user
    user = User(
        email=email,
        name=name,
        picture_url=picture_url,
        oauth_provider=oauth_provider,
        oauth_sub=oauth_sub,
        last_login_at=func.now(),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


# --- Google OAuth ---


@router.get("/google/login")
async def google_login(request: Request):
    """Redirect to Google OAuth."""
    client = get_google_client()
    if not client:
        raise HTTPException(status_code=501, detail="Google OAuth not configured")

    redirect_uri = f"{settings.base_url}/auth/google/callback"
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/google/callback")
async def google_callback(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Handle Google OAuth callback."""
    client = get_google_client()
    if not client:
        raise HTTPException(status_code=501, detail="Google OAuth not configured")

    try:
        token = await client.authorize_access_token(request)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth error: {e}")

    userinfo = token.get("userinfo")
    if not userinfo:
        raise HTTPException(status_code=400, detail="Failed to get user info")

    email = userinfo.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Email not provided by Google")

    # Only accept verified emails
    if not userinfo.get("email_verified", False):
        raise HTTPException(status_code=400, detail="Email not verified with Google")

    user = await get_or_create_user(
        session=session,
        email=email,
        name=userinfo.get("name"),
        picture_url=userinfo.get("picture"),
        oauth_provider="google",
        oauth_sub=userinfo["sub"],
    )

    response = RedirectResponse(url="/dashboard", status_code=302)
    set_session_cookie(response, user.id)
    return response


# --- Microsoft OAuth ---


@router.get("/microsoft/login")
async def microsoft_login(request: Request):
    """Redirect to Microsoft OAuth."""
    client = get_microsoft_client()
    if not client:
        raise HTTPException(status_code=501, detail="Microsoft OAuth not configured")

    redirect_uri = f"{settings.base_url}/auth/microsoft/callback"
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/microsoft/callback")
async def microsoft_callback(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Handle Microsoft OAuth callback."""
    client = get_microsoft_client()
    if not client:
        raise HTTPException(status_code=501, detail="Microsoft OAuth not configured")

    try:
        token = await client.authorize_access_token(request)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth error: {e}")

    userinfo = token.get("userinfo")
    if not userinfo:
        raise HTTPException(status_code=400, detail="Failed to get user info")

    email = userinfo.get("email") or userinfo.get("preferred_username")
    if not email:
        raise HTTPException(status_code=400, detail="Email not provided by Microsoft")

    user = await get_or_create_user(
        session=session,
        email=email,
        name=userinfo.get("name"),
        picture_url=None,  # Microsoft doesn't include picture in standard claims
        oauth_provider="microsoft",
        oauth_sub=userinfo["sub"],
    )

    response = RedirectResponse(url="/dashboard", status_code=302)
    set_session_cookie(response, user.id)
    return response


# --- Logout ---


@router.post("/logout")
async def logout():
    """Clear session cookie and redirect to home."""
    response = RedirectResponse(url="/", status_code=302)
    clear_session_cookie(response)
    return response


@router.get("/logout")
async def logout_get():
    """Clear session cookie and redirect to home (GET for convenience)."""
    response = RedirectResponse(url="/", status_code=302)
    clear_session_cookie(response)
    return response
