"""Gap detection and filling: find games that weren't ingested and retry."""

import logging

from sqlalchemy import and_, select

from pitchdb.database import async_session
from pitchdb.ingest.backfill import ingest_game
from pitchdb.ingest.client import MLBClient
from pitchdb.models import Game

logger = logging.getLogger(__name__)


async def check_and_fill_gaps() -> None:
    """Find games with pitches_ingested=FALSE and status=Final, re-attempt ingestion."""
    async with async_session() as session:
        result = await session.execute(
            select(Game)
            .where(
                and_(
                    Game.pitches_ingested == False,  # noqa: E712
                    Game.status == "Final",
                )
            )
            .order_by(Game.game_date)
        )
        gap_games = result.scalars().all()

    if not gap_games:
        logger.info("No gaps found")
        return

    logger.info("Found %d games with missing pitches", len(gap_games))

    async with MLBClient() as client:
        for game in gap_games:
            logger.info("Re-attempting game %d (%s)", game.game_pk, game.game_date)
            schedule_entry = {
                "gamePk": game.game_pk,
                "gameType": game.game_type,
                "status": {"abstractGameState": "Final", "detailedState": game.status},
                "teams": {
                    "home": {
                        "team": {"id": game.home_team_id, "name": game.home_team_name}
                    },
                    "away": {
                        "team": {"id": game.away_team_id, "name": game.away_team_name}
                    },
                },
                "venue": {"id": game.venue_id, "name": game.venue_name},
            }
            async with async_session() as session:
                try:
                    await ingest_game(
                        client, session, game.game_pk, game.game_date, schedule_entry
                    )
                except Exception:
                    logger.exception("Failed to fill gap for game %d", game.game_pk)

    logger.info("Gap check complete")
