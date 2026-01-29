"""API usage tracking middleware."""

import time
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from pitchdb.database import async_session
from pitchdb.models import ApiKey, ApiUsage


class UsageTrackingMiddleware(BaseHTTPMiddleware):
    """Middleware to track API usage for authenticated requests to /api/v1/*."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Only track /api/v1/* endpoints
        if not request.url.path.startswith("/api/v1/"):
            return await call_next(request)

        start_time = time.time()
        response = await call_next(request)
        response_time_ms = int((time.time() - start_time) * 1000)

        # Get the API key ID from request state (set by auth dependency)
        api_key_id = getattr(request.state, "api_key_id", None)

        if api_key_id is not None:
            # Track usage asynchronously (non-blocking)
            try:
                async with async_session() as session:
                    usage = ApiUsage(
                        api_key_id=api_key_id,
                        endpoint=request.url.path,
                        method=request.method,
                        status_code=response.status_code,
                        response_time_ms=response_time_ms,
                    )
                    session.add(usage)
                    await session.commit()
            except Exception:
                # Don't fail the request if usage tracking fails
                pass

        return response
