"""Daily update job: ingest yesterday's games and re-check recent incomplete games."""

import logging
from datetime import date, timedelta

from sqlalchemy import select

from pitchdb.database import async_session
from pitchdb.ingest.backfill import ingest_game
from pitchdb.ingest.client import MLBClient
from pitchdb.models import Game

logger = logging.getLogger(__name__)


async def daily_update() -> None:
    """Ingest yesterday's games and re-check recent non-Final games."""
    yesterday = date.today() - timedelta(days=1)

    async with MLBClient() as client:
        # 1. Ingest yesterday's completed games
        logger.info("Daily update: processing %s", yesterday.isoformat())
        games = await client.get_schedule(yesterday)
        final_games = [
            g for g in games
            if g.get("status", {}).get("abstractGameState") == "Final"
        ]

        for game in final_games:
            game_pk = game["gamePk"]
            async with async_session() as session:
                try:
                    await ingest_game(client, session, game_pk, yesterday, game)
                except Exception:
                    logger.exception("Error ingesting game %d", game_pk)

        # 2. Re-check games from past 3 days that aren't Final
        logger.info("Checking recent non-final games...")
        three_days_ago = date.today() - timedelta(days=3)
        for day_offset in range(3):
            check_date = three_days_ago + timedelta(days=day_offset)
            games = await client.get_schedule(check_date)
            newly_final = [
                g for g in games
                if g.get("status", {}).get("abstractGameState") == "Final"
            ]
            for game in newly_final:
                game_pk = game["gamePk"]
                async with async_session() as session:
                    try:
                        await ingest_game(
                            client, session, game_pk, check_date, game
                        )
                    except Exception:
                        logger.exception("Error ingesting game %d", game_pk)

    logger.info("Daily update complete")
