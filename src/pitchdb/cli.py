"""CLI entrypoints for pitchdb."""

import asyncio
import hashlib
import logging
import secrets
from datetime import date, timedelta

import click
import uvicorn

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s - %(message)s",
)


@click.group()
def cli():
    """pitchdb - Open-source baseball pitch data API."""
    pass


@cli.command()
@click.option("--host", default=None, help="Host to bind to")
@click.option("--port", default=None, type=int, help="Port to bind to")
@click.option("--no-scheduler", is_flag=True, help="Disable background scheduler")
def serve(host: str | None, port: int | None, no_scheduler: bool):
    """Start the API server."""
    from pitchdb.api.app import create_app
    from pitchdb.config import settings

    h = host or settings.api_host
    p = port or settings.api_port

    app = create_app()

    if not no_scheduler:
        from pitchdb.scheduler import create_scheduler
        scheduler = create_scheduler()
        scheduler.start()
        click.echo(f"Scheduler started (daily update: {settings.daily_update_cron}, gap check: {settings.gap_check_cron})")

    click.echo(f"Starting server on {h}:{p}")
    click.echo(f"API docs: http://{h}:{p}/docs")
    uvicorn.run(app, host=h, port=p)


@cli.command()
@click.option("--start-date", type=click.DateTime(formats=["%Y-%m-%d"]), default=None)
@click.option("--end-date", type=click.DateTime(formats=["%Y-%m-%d"]), default=None)
def backfill(start_date, end_date):
    """Run historical backfill."""
    from pitchdb.config import settings
    from pitchdb.ingest.backfill import backfill as run_backfill

    if start_date is None:
        sd = date(settings.backfill_start_year, 4, 1)
    else:
        sd = start_date.date()

    if end_date is None:
        ed = date.today() - timedelta(days=1)
    else:
        ed = end_date.date()

    click.echo(f"Backfilling from {sd} to {ed}...")
    asyncio.run(run_backfill(sd, ed))
    click.echo("Backfill complete.")


@cli.command()
def update():
    """Run daily update manually."""
    from pitchdb.ingest.daily import daily_update

    click.echo("Running daily update...")
    asyncio.run(daily_update())
    click.echo("Done.")


@cli.command("check-gaps")
def check_gaps():
    """Check for and fill ingestion gaps."""
    from pitchdb.ingest.gaps import check_and_fill_gaps

    click.echo("Checking for gaps...")
    asyncio.run(check_and_fill_gaps())
    click.echo("Done.")


@cli.command("create-key")
@click.option("--label", required=True, help="Human-readable label for this key")
def create_key(label: str):
    """Create a new API key."""

    async def _create():
        from sqlalchemy.ext.asyncio import AsyncSession

        from pitchdb.database import async_session
        from pitchdb.models import ApiKey

        raw_key = secrets.token_urlsafe(32)
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        async with async_session() as session:
            api_key = ApiKey(key_hash=key_hash, label=label)
            session.add(api_key)
            await session.commit()

        return raw_key

    key = asyncio.run(_create())
    click.echo(f"API Key created (label: {label})")
    click.echo(f"Key: {key}")
    click.echo("Store this key securely - it cannot be retrieved again.")


@cli.command("list-keys")
def list_keys():
    """List all API keys."""

    async def _list():
        from sqlalchemy import select

        from pitchdb.database import async_session
        from pitchdb.models import ApiKey

        async with async_session() as session:
            result = await session.execute(select(ApiKey).order_by(ApiKey.id))
            return result.scalars().all()

    keys = asyncio.run(_list())
    if not keys:
        click.echo("No API keys found.")
        return

    click.echo(f"{'ID':<5} {'Label':<30} {'Active':<8} {'Created':<20} {'Last Used':<20}")
    click.echo("-" * 83)
    for k in keys:
        last_used = str(k.last_used_at)[:19] if k.last_used_at else "Never"
        created = str(k.created_at)[:19] if k.created_at else ""
        click.echo(
            f"{k.id:<5} {(k.label or ''):<30} {'Yes' if k.is_active else 'No':<8} {created:<20} {last_used:<20}"
        )


@cli.command("revoke-key")
@click.argument("key_id", type=int)
def revoke_key(key_id: int):
    """Revoke an API key by ID."""

    async def _revoke():
        from sqlalchemy import select, update

        from pitchdb.database import async_session
        from pitchdb.models import ApiKey

        async with async_session() as session:
            result = await session.execute(
                select(ApiKey).where(ApiKey.id == key_id)
            )
            key = result.scalar_one_or_none()
            if key is None:
                return False
            await session.execute(
                update(ApiKey).where(ApiKey.id == key_id).values(is_active=False)
            )
            await session.commit()
            return True

    if asyncio.run(_revoke()):
        click.echo(f"Key {key_id} revoked.")
    else:
        click.echo(f"Key {key_id} not found.")


if __name__ == "__main__":
    cli()
