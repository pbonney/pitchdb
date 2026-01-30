#!/bin/bash
# Set up GitHub repository secrets for production deployment
# Requires: GitHub CLI (gh) authenticated with repo access
#
# Usage: ./scripts/setup-github-secrets.sh
#
# This script will prompt for each secret value interactively.
# Alternatively, set environment variables before running:
#   export PROD_DATABASE_URL="postgresql://..."
#   ./scripts/setup-github-secrets.sh

set -e

# Check if gh CLI is installed and authenticated
if ! command -v gh &> /dev/null; then
    echo "Error: GitHub CLI (gh) is not installed."
    echo "Install it from: https://cli.github.com/"
    exit 1
fi

if ! gh auth status &> /dev/null; then
    echo "Error: GitHub CLI is not authenticated."
    echo "Run: gh auth login"
    exit 1
fi

REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)
if [ -z "$REPO" ]; then
    echo "Error: Not in a GitHub repository or remote not set."
    exit 1
fi

echo "Setting up secrets for repository: $REPO"
echo "================================================"
echo ""

# Function to set a secret
set_secret() {
    local name=$1
    local env_var=$2
    local description=$3
    local required=$4

    echo "Setting $name..."
    echo "  $description"

    # Check if already set via environment variable
    local value="${!env_var}"

    if [ -z "$value" ]; then
        if [ "$required" = "true" ]; then
            read -sp "  Enter value (required): " value
            echo ""
            if [ -z "$value" ]; then
                echo "  Error: $name is required"
                exit 1
            fi
        else
            read -sp "  Enter value (or press Enter to skip): " value
            echo ""
            if [ -z "$value" ]; then
                echo "  Skipped."
                return
            fi
        fi
    else
        echo "  Using value from \$$env_var"
    fi

    echo "$value" | gh secret set "$name"
    echo "  Set successfully."
    echo ""
}

# Function to set a variable (non-sensitive)
set_variable() {
    local name=$1
    local default=$2
    local description=$3

    echo "Setting variable $name..."
    echo "  $description"
    echo "  Default: $default"

    read -p "  Enter value (or press Enter for default): " value
    value="${value:-$default}"

    gh variable set "$name" --body "$value"
    echo "  Set to: $value"
    echo ""
}

echo "=== Required Secrets ==="
echo ""

set_secret "DATABASE_URL" "PROD_DATABASE_URL" \
    "PostgreSQL connection string (e.g., postgresql+asyncpg://user:pass@host:5432/db)" \
    "true"

set_secret "SESSION_SECRET" "PROD_SESSION_SECRET" \
    "Session encryption key (generate with: python -c \"import secrets; print(secrets.token_hex(32))\")" \
    "true"

echo ""
echo "=== OAuth Secrets (Optional) ==="
echo "Skip these if you don't need OAuth authentication."
echo ""

set_secret "GOOGLE_CLIENT_ID" "PROD_GOOGLE_CLIENT_ID" \
    "Google OAuth Client ID" \
    "false"

set_secret "GOOGLE_CLIENT_SECRET" "PROD_GOOGLE_CLIENT_SECRET" \
    "Google OAuth Client Secret" \
    "false"

set_secret "MICROSOFT_CLIENT_ID" "PROD_MICROSOFT_CLIENT_ID" \
    "Microsoft OAuth Client ID" \
    "false"

set_secret "MICROSOFT_CLIENT_SECRET" "PROD_MICROSOFT_CLIENT_SECRET" \
    "Microsoft OAuth Client Secret" \
    "false"

echo ""
echo "=== Repository Variables (Non-Sensitive) ==="
echo ""

set_variable "BASE_URL" "https://app.pitch-db.com" \
    "Public URL of the application"

echo ""
echo "================================================"
echo "Setup complete!"
echo ""
echo "View secrets: gh secret list"
echo "View variables: gh variable list"
echo ""
echo "To update a secret later:"
echo "  gh secret set SECRET_NAME"
echo ""
