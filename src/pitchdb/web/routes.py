"""Web page routes for the dashboard."""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.api.session import get_optional_user
from pitchdb.config import settings
from pitchdb.database import get_session
from pitchdb.models import ApiKey, User

router = APIRouter(tags=["web"])

# Set up Jinja2 templates
templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))


@router.get("/", response_class=HTMLResponse)
async def home(
    request: Request,
    user: User | None = Depends(get_optional_user),
):
    """Home page - redirect to dashboard if logged in, otherwise show login."""
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)

    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "google_enabled": settings.google_oauth_enabled,
            "microsoft_enabled": settings.microsoft_oauth_enabled,
        },
    )


@router.get("/login", response_class=HTMLResponse)
async def login(
    request: Request,
    user: User | None = Depends(get_optional_user),
):
    """Login page."""
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)

    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "google_enabled": settings.google_oauth_enabled,
            "microsoft_enabled": settings.microsoft_oauth_enabled,
        },
    )


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    """Main dashboard page."""
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    # Get user's API keys
    result = await session.execute(
        select(ApiKey)
        .where(ApiKey.user_id == user.id)
        .order_by(ApiKey.created_at.desc())
    )
    api_keys = result.scalars().all()

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "api_keys": api_keys,
        },
    )


# --- HTMX Partials ---


@router.get("/partials/api-keys", response_class=HTMLResponse)
async def api_keys_partial(
    request: Request,
    user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    """HTMX partial for API keys table."""
    if not user:
        return HTMLResponse(status_code=401)

    result = await session.execute(
        select(ApiKey)
        .where(ApiKey.user_id == user.id)
        .order_by(ApiKey.created_at.desc())
    )
    api_keys = result.scalars().all()

    return templates.TemplateResponse(
        request,
        "partials/api_keys.html",
        {"api_keys": api_keys},
    )


@router.get("/partials/usage", response_class=HTMLResponse)
async def usage_partial(
    request: Request,
    user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    """HTMX partial for usage stats."""
    if not user:
        return HTMLResponse(status_code=401)

    # Import here to avoid circular imports
    from pitchdb.api.routers.dashboard_api import (
        get_daily_usage,
        get_endpoint_breakdown,
        get_usage_stats,
    )

    result = await session.execute(
        select(ApiKey.id).where(ApiKey.user_id == user.id)
    )
    api_key_ids = [row[0] for row in result.all()]

    stats = await get_usage_stats(session, api_key_ids)
    by_endpoint = await get_endpoint_breakdown(session, api_key_ids)
    daily = await get_daily_usage(session, api_key_ids)

    return templates.TemplateResponse(
        request,
        "partials/usage.html",
        {
            "stats": stats,
            "by_endpoint": by_endpoint,
            "daily": daily,
        },
    )
