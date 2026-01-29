#!/bin/bash
# Setup local development environment
# Usage: ./scripts/setup-env.sh

set -e

ENV_FILE=".env"
ENV_EXAMPLE=".env.example"

echo "Setting up local environment..."

# Check if .env already exists
if [ -f "$ENV_FILE" ]; then
    read -p ".env already exists. Overwrite? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
fi

# Copy example file
cp "$ENV_EXAMPLE" "$ENV_FILE"

# Generate session secret
SESSION_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS
    sed -i '' "s/^SESSION_SECRET=$/SESSION_SECRET=$SESSION_SECRET/" "$ENV_FILE"
else
    # Linux
    sed -i "s/^SESSION_SECRET=$/SESSION_SECRET=$SESSION_SECRET/" "$ENV_FILE"
fi

echo "Created $ENV_FILE with generated SESSION_SECRET"
echo ""
echo "Next steps:"
echo "1. Edit $ENV_FILE to add your OAuth credentials (optional)"
echo "2. Start the database: docker-compose up -d postgres"
echo "3. Run migrations: alembic upgrade head"
echo "4. Start the server: pitchdb serve"
echo ""
echo "OAuth Setup (optional):"
echo "  Google: https://console.cloud.google.com/apis/credentials"
echo "    - Create OAuth 2.0 Client ID"
echo "    - Add redirect URI: http://localhost:8000/auth/google/callback"
echo ""
echo "  Microsoft: https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps"
echo "    - Register new application"
echo "    - Add redirect URI: http://localhost:8000/auth/microsoft/callback"
