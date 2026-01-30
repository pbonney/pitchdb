_This project is licensed under the MIT License - see the [LICENSE.txt](LICENSE.txt) file for details._

# pitchdb

Self-hosted baseball pitch data API. Ingests pitch-by-pitch Statcast data (2015-present) from the MLB Stats API, stores it in PostgreSQL, and serves it via a REST API.

## Quick Start (Docker)

```bash
./setup.sh
```

This starts PostgreSQL + the API server, runs migrations, creates a default API key, and prints it.

## Quick Start (Local)

Requires Python 3.12+, PostgreSQL 16+, and [uv](https://docs.astral.sh/uv/).

```bash
./setup.sh --local
```

Or manually:

```bash
uv sync
cp .env.example .env
# Edit .env with your database URL
uv run alembic upgrade head
uv run pitchdb create-key --label "mykey"
uv run pitchdb serve
```

## Backfill Historical Data

```bash
# Docker
docker compose run --rm app python -m pitchdb.cli backfill --start-date 2024-10-01 --end-date 2024-10-05

# Local
uv run pitchdb backfill --start-date 2024-10-01 --end-date 2024-10-05
```

Full historical backfill (2015-present):

```bash
uv run pitchdb backfill
```

## API Usage

All endpoints (except `/health`) require an `X-API-Key` header.

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check (no auth) |
| GET | `/api/v1/pitches` | Query pitches with filters |
| GET | `/api/v1/games` | Query games |
| GET | `/api/v1/games/{game_pk}` | Single game detail |
| GET | `/api/v1/games/{game_pk}/pitches` | All pitches for a game |
| GET | `/api/v1/players` | Search players |
| GET | `/api/v1/players/{player_id}` | Player detail |
| GET | `/api/v1/players/{player_id}/pitches` | Pitches thrown/faced by player |
| GET | `/api/v1/status` | Ingestion status |

### Example Queries

```bash
# Health check
curl http://localhost:8000/health

# Query pitches by pitcher
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/pitches?pitcher_id=543037&limit=10"

# Query by date range
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/pitches?date_from=2024-10-01&date_to=2024-10-05&pitch_type=FF"

# Search players
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/players?name=ohtani"

# All pitches in a game
curl -H "X-API-Key: YOUR_KEY" \
  "http://localhost:8000/api/v1/games/745354/pitches"
```

### Pitch Query Filters

| Parameter | Type | Description |
|-----------|------|-------------|
| `pitcher_id` | int | MLB pitcher ID |
| `batter_id` | int | MLB batter ID |
| `game_pk` | int | MLB game ID |
| `pitch_type` | string | FF, SL, CU, CH, etc. |
| `date_from` | date | Start date (YYYY-MM-DD) |
| `date_to` | date | End date (YYYY-MM-DD) |
| `min_speed` | float | Minimum velocity (mph) |
| `max_speed` | float | Maximum velocity (mph) |
| `min_spin_rate` | float | Minimum spin rate (RPM) |
| `max_spin_rate` | float | Maximum spin rate (RPM) |
| `is_swing` | bool | Filter to swings |
| `is_whiff` | bool | Filter to whiffs |
| `is_in_play` | bool | Filter to balls in play |
| `limit` | int | Results per page (default 100, max 10000) |
| `offset` | int | Pagination offset |

Interactive API docs are available at `http://localhost:8000/docs`.

## CLI Commands

```bash
pitchdb serve                              # Start API server
pitchdb backfill [--start-date] [--end-date]  # Historical backfill
pitchdb update                             # Run daily update
pitchdb check-gaps                         # Find and fill missing games
pitchdb create-key --label "name"          # Create API key
pitchdb list-keys                          # List all keys
pitchdb revoke-key <id>                    # Revoke a key
```

## Automation

The server runs two background jobs:

- **Daily update** (default 6 AM ET): Ingests yesterday's games and re-checks recent incomplete games
- **Gap check** (default Sunday 3 AM ET): Finds and re-attempts any failed ingestions

Configure schedules via `DAILY_UPDATE_CRON` and `GAP_CHECK_CRON` in `.env`.

## Web Dashboard

The web dashboard provides OAuth login (Google/Microsoft) and API key management.

### Setup

```bash
# Generate .env with session secret
./scripts/setup-env.sh

# (Optional) Add OAuth credentials to .env
# See docs/SECRETS.md for details
```

### Endpoints

| Path | Description |
|------|-------------|
| `/login` | OAuth login page |
| `/dashboard` | API key management & usage stats |
| `/auth/google/login` | Start Google OAuth flow |
| `/auth/microsoft/login` | Start Microsoft OAuth flow |

For detailed OAuth setup and secrets management, see [docs/SECRETS.md](docs/SECRETS.md).

## Development

```bash
uv sync --dev
uv run pytest tests/ -v
```

## Deploy to AWS

Deploy to AWS using ECS Fargate and RDS PostgreSQL (~$30-40/month):

```bash
./deploy/aws/deploy.sh --create
```

This creates an ECR repository, RDS database, and ECS service. See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed instructions, post-deployment steps, and troubleshooting.

## Data Schema

Each pitch record contains:

- **Identification**: game_pk, at_bat_index, pitch_number, inning, half_inning
- **Matchup**: pitcher_id, batter_id
- **Classification**: pitch_type, pitch_name
- **Velocity**: start_speed, end_speed
- **Spin**: spin_rate, spin_direction
- **Movement**: break_x, break_z
- **Location**: plate_x, plate_z, zone, sz_top, sz_bottom
- **Release**: release_pos_x/y/z, extension
- **Physics**: vx0, vy0, vz0, ax, ay, az
- **Result**: call_type, call_description, is_strike, is_ball, is_in_play, is_swing, is_whiff
- **Count**: balls, strikes, outs
- **Batted ball**: launch_speed, launch_angle, hit_distance, batted_ball_type
- **At-bat outcome**: event, event_type (on last pitch only)
- **Situation**: runners_on_1b/2b/3b
