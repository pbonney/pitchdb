"""Historical backfill: ingest all games from a date range."""

import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from pitchdb.database import async_session
from pitchdb.ingest.client import MLBClient
from pitchdb.ingest.parser import parse_game, parse_pitches, parse_players
from pitchdb.models import Game, Pitch, Player

logger = logging.getLogger(__name__)


async def ingest_game(
    client: MLBClient,
    session: AsyncSession,
    game_pk: int,
    game_date: date,
    schedule_entry: dict,
) -> int:
    """Ingest a single game. Returns number of pitches inserted."""
    # Check if already ingested
    existing = await session.execute(
        select(Game.pitches_ingested).where(Game.game_pk == game_pk)
    )
    row = existing.scalar_one_or_none()
    if row is True:
        logger.debug("Game %d already ingested, skipping", game_pk)
        return 0

    # Fetch live feed
    feed = await client.get_live_feed(game_pk)
    if not feed:
        logger.warning("Could not fetch live feed for game %d", game_pk)
        return 0

    # Parse game data
    game_row = parse_game(schedule_entry, game_date)
    game_stmt = (
        pg_insert(Game)
        .values(**game_row)
        .on_conflict_do_update(
            index_elements=["game_pk"],
            set_={k: v for k, v in game_row.items() if k != "game_pk"},
        )
    )
    await session.execute(game_stmt)

    # Parse and upsert players
    players = parse_players(feed)
    for p in players:
        if p.get("player_id") is None:
            continue
        player_stmt = (
            pg_insert(Player)
            .values(**p)
            .on_conflict_do_update(
                index_elements=["player_id"],
                set_={k: v for k, v in p.items() if k != "player_id"},
            )
        )
        await session.execute(player_stmt)

    # Parse and insert pitches
    pitches = parse_pitches(feed, game_pk)
    if not pitches:
        logger.info("No pitches found for game %d", game_pk)
        # Still mark as ingested if game is Final
        await session.execute(
            Game.__table__.update()
            .where(Game.game_pk == game_pk)
            .values(pitches_ingested=True)
        )
        await session.commit()
        return 0

    # Batch insert with ON CONFLICT DO NOTHING
    pitch_stmt = pg_insert(Pitch).on_conflict_do_nothing(
        index_elements=["game_pk", "at_bat_index", "pitch_number"]
    )
    await session.execute(pitch_stmt, pitches)

    # Mark game as ingested
    await session.execute(
        Game.__table__.update()
        .where(Game.game_pk == game_pk)
        .values(pitches_ingested=True)
    )
    await session.commit()

    logger.info("Game %d: inserted %d pitches", game_pk, len(pitches))
    return len(pitches)


async def backfill(start_date: date, end_date: date) -> None:
    """Backfill all games from start_date to end_date inclusive."""
    total_pitches = 0
    total_games = 0

    async with MLBClient() as client:
        current = start_date
        while current <= end_date:
            logger.info("Processing date: %s", current.isoformat())

            games = await client.get_schedule(current)
            final_games = [
                g
                for g in games
                if g.get("status", {}).get("abstractGameState") == "Final"
            ]

            if not final_games:
                logger.info("No final games for %s", current.isoformat())
                current += timedelta(days=1)
                continue

            logger.info(
                "Found %d final games for %s", len(final_games), current.isoformat()
            )

            for game in final_games:
                game_pk = game["gamePk"]
                async with async_session() as session:
                    try:
                        count = await ingest_game(
                            client, session, game_pk, current, game
                        )
                        total_pitches += count
                        if count > 0:
                            total_games += 1
                    except Exception:
                        logger.exception("Error ingesting game %d", game_pk)

            current += timedelta(days=1)

    logger.info("Backfill complete: %d games, %d pitches", total_games, total_pitches)
