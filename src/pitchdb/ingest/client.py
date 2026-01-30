"""MLB Stats API HTTP client with rate limiting and retries."""

import asyncio
import logging
from datetime import date

import httpx

logger = logging.getLogger(__name__)

MLB_BASE_URL = "https://statsapi.mlb.com"

# Respectful rate limiting
REQUEST_DELAY = 1.5  # seconds between requests
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 2  # exponential backoff base


class MLBClient:
    def __init__(self, delay: float = REQUEST_DELAY):
        self._delay = delay
        self._semaphore = asyncio.Semaphore(1)
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            base_url=MLB_BASE_URL,
            timeout=30.0,
            headers={"User-Agent": "pitchdb/0.1.0"},
        )
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    async def _request(self, path: str) -> dict | None:
        """Make a rate-limited request with retries."""
        async with self._semaphore:
            for attempt in range(MAX_RETRIES):
                try:
                    resp = await self._client.get(path)
                    if resp.status_code == 200:
                        await asyncio.sleep(self._delay)
                        return resp.json()
                    if resp.status_code in (429, 500, 502, 503, 504):
                        wait = RETRY_BACKOFF_BASE ** (attempt + 1)
                        logger.warning(
                            "MLB API returned %d for %s, retrying in %ds (attempt %d/%d)",
                            resp.status_code,
                            path,
                            wait,
                            attempt + 1,
                            MAX_RETRIES,
                        )
                        await asyncio.sleep(wait)
                        continue
                    logger.error("MLB API returned %d for %s", resp.status_code, path)
                    return None
                except httpx.HTTPError as e:
                    wait = RETRY_BACKOFF_BASE ** (attempt + 1)
                    logger.warning(
                        "HTTP error for %s: %s, retrying in %ds", path, e, wait
                    )
                    await asyncio.sleep(wait)

            logger.error("Exhausted retries for %s", path)
            return None

    async def get_schedule(self, game_date: date) -> list[dict]:
        """Get list of games for a given date."""
        path = (
            f"/api/v1/schedule?date={game_date.isoformat()}&sportId=1&hydrate=linescore"
        )
        data = await self._request(path)
        if not data:
            return []
        games = []
        for date_entry in data.get("dates", []):
            for game in date_entry.get("games", []):
                games.append(game)
        return games

    async def get_live_feed(self, game_pk: int) -> dict | None:
        """Get full live feed for a game (contains all pitch data)."""
        path = f"/api/v1.1/game/{game_pk}/feed/live"
        return await self._request(path)
