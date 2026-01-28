#!/bin/bash
set -e

echo "=== pitchdb setup ==="
echo ""

MODE="${1:-docker}"

if [ "$MODE" = "--local" ] || [ "$MODE" = "local" ]; then
    echo "Setting up for local development..."
    echo ""

    # 1. Copy .env if not exists
    if [ ! -f .env ]; then
        cp .env.example .env
        sed -i.bak 's|postgres:5432|localhost:5432|g' .env 2>/dev/null || \
            sed -i '' 's|postgres:5432|localhost:5432|g' .env
        rm -f .env.bak
        echo "Created .env (configured for localhost)"
    fi

    # 2. Install dependencies
    echo "Installing dependencies..."
    uv sync

    # 3. Run migrations
    echo "Running database migrations..."
    uv run alembic upgrade head

    # 4. Create default API key
    echo ""
    echo "Creating default API key..."
    uv run pitchdb create-key --label "default"

    echo ""
    echo "=== Setup complete ==="
    echo ""
    echo "Start the server:"
    echo "  uv run pitchdb serve"
    echo ""
    echo "Run a backfill (e.g. Oct 2024):"
    echo "  uv run pitchdb backfill --start-date 2024-10-01 --end-date 2024-10-05"
    echo ""
    echo "API docs: http://localhost:8000/docs"

else
    echo "Setting up with Docker..."
    echo ""

    # 1. Copy .env if not exists
    if [ ! -f .env ]; then
        cp .env.example .env
        echo "Created .env from template"
    fi

    # 2. Start postgres
    echo "Starting PostgreSQL..."
    docker compose up -d postgres
    echo "Waiting for PostgreSQL to be ready..."
    sleep 5

    # 3. Run migrations
    echo "Running database migrations..."
    docker compose run --rm app alembic upgrade head

    # 4. Create default API key
    echo ""
    echo "Creating default API key..."
    docker compose run --rm app python -m pitchdb.cli create-key --label "default"

    # 5. Start app
    echo ""
    echo "Starting application..."
    docker compose up -d app

    echo ""
    echo "=== Setup complete ==="
    echo ""
    echo "API server: http://localhost:8000"
    echo "API docs:   http://localhost:8000/docs"
    echo ""
    echo "Run a backfill (e.g. Oct 2024):"
    echo "  docker compose run --rm app python -m pitchdb.cli backfill --start-date 2024-10-01 --end-date 2024-10-05"
    echo ""
    echo "View logs:"
    echo "  docker compose logs -f app"
fi
