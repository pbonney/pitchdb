"""Health check endpoint (no auth required)."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from pitchdb.api.schemas import HealthResponse
from pitchdb.database import async_session

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health():
    try:
        async with async_session() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unhealthy"})
    return HealthResponse()
