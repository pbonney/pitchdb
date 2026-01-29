# Environment Variables & Secrets Management

This document describes how to manage environment variables for local development and production deployment.

## Quick Start

### Local Development

```bash
# Generate .env file with a new session secret
./scripts/setup-env.sh

# Edit .env to add OAuth credentials (optional)
vim .env

# Start the server
pitchdb serve
```

### Production (GitHub Actions)

```bash
# Set up GitHub repository secrets interactively
./scripts/setup-github-secrets.sh
```

---

## Environment Variables Reference

### Required

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://user:pass@host:5432/pitchdb` |
| `SESSION_SECRET` | 64-character hex string for JWT signing | Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |

### Optional - OAuth

| Variable | Description | Where to get it |
|----------|-------------|-----------------|
| `GOOGLE_CLIENT_ID` | Google OAuth client ID | [Google Cloud Console](https://console.cloud.google.com/apis/credentials) |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret | Same as above |
| `MICROSOFT_CLIENT_ID` | Microsoft/Azure AD client ID | [Azure Portal](https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps) |
| `MICROSOFT_CLIENT_SECRET` | Microsoft/Azure AD client secret | Same as above |

### Optional - Configuration

| Variable | Description | Default |
|----------|-------------|---------|
| `BASE_URL` | Public URL for OAuth callbacks | `http://localhost:8000` |
| `API_HOST` | Server bind address | `0.0.0.0` |
| `API_PORT` | Server port | `8000` |
| `SESSION_EXPIRE_HOURS` | Session lifetime | `168` (1 week) |

---

## Local Development Setup

### 1. Create `.env` file

```bash
./scripts/setup-env.sh
```

This copies `.env.example` and generates a random `SESSION_SECRET`.

### 2. (Optional) Configure OAuth

To enable Google Sign-In:

1. Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create a new OAuth 2.0 Client ID
3. Set authorized redirect URI: `http://localhost:8000/auth/google/callback`
4. Copy Client ID and Secret to `.env`:
   ```
   GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-client-secret
   ```

To enable Microsoft Sign-In:

1. Go to [Azure Portal - App Registrations](https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps)
2. Register a new application
3. Add redirect URI: `http://localhost:8000/auth/microsoft/callback`
4. Create a client secret under "Certificates & secrets"
5. Copy Application ID and Secret to `.env`:
   ```
   MICROSOFT_CLIENT_ID=your-application-id
   MICROSOFT_CLIENT_SECRET=your-client-secret
   ```

---

## Production Setup (GitHub Actions)

### Option A: Interactive Setup

```bash
# Requires GitHub CLI (gh) authenticated
./scripts/setup-github-secrets.sh
```

### Option B: Manual Setup

1. Go to your GitHub repository → Settings → Secrets and variables → Actions

2. Add these **Secrets** (sensitive values):

   | Secret Name | Value |
   |------------|-------|
   | `DATABASE_URL` | Your production PostgreSQL URL |
   | `SESSION_SECRET` | Generate: `python -c "import secrets; print(secrets.token_hex(32))"` |
   | `GOOGLE_CLIENT_ID` | Production Google OAuth Client ID |
   | `GOOGLE_CLIENT_SECRET` | Production Google OAuth Secret |
   | `MICROSOFT_CLIENT_ID` | Production Microsoft Client ID |
   | `MICROSOFT_CLIENT_SECRET` | Production Microsoft Secret |

3. Add these **Variables** (non-sensitive values):

   | Variable Name | Value |
   |--------------|-------|
   | `BASE_URL` | `https://app.pitch-db.com` |

### Option C: Using `gh` CLI directly

```bash
# Set secrets
gh secret set DATABASE_URL
gh secret set SESSION_SECRET
gh secret set GOOGLE_CLIENT_ID
gh secret set GOOGLE_CLIENT_SECRET

# Set variables
gh variable set BASE_URL --body "https://app.pitch-db.com"

# Verify
gh secret list
gh variable list
```

---

## OAuth Redirect URIs

When configuring OAuth providers, add these redirect URIs:

### Local Development
- Google: `http://localhost:8000/auth/google/callback`
- Microsoft: `http://localhost:8000/auth/microsoft/callback`

### Production
- Google: `https://app.pitch-db.com/auth/google/callback`
- Microsoft: `https://app.pitch-db.com/auth/microsoft/callback`

---

## Security Best Practices

1. **Never commit `.env` files** - Already in `.gitignore`
2. **Rotate secrets periodically** - Especially `SESSION_SECRET` (will log out all users)
3. **Use different OAuth apps** for dev vs production
4. **Limit OAuth scopes** - We only request `openid email profile`
5. **Use GitHub environments** for production secrets with required reviewers

---

## Troubleshooting

### "OAuth not configured" error
- Check that both `*_CLIENT_ID` and `*_CLIENT_SECRET` are set
- Verify no extra whitespace in values

### "Invalid redirect URI" from OAuth provider
- Ensure `BASE_URL` matches exactly what's configured in the OAuth provider
- Check for http vs https mismatch

### Session issues after deployment
- If `SESSION_SECRET` changed, all existing sessions are invalidated
- Users will need to log in again
