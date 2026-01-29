"""OAuth integration with Google and Microsoft using authlib."""

from authlib.integrations.starlette_client import OAuth
from starlette.config import Config

from pitchdb.config import settings

# Create OAuth instance
oauth = OAuth()

# Google OAuth
if settings.google_oauth_enabled:
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )

# Microsoft OAuth (Azure AD)
if settings.microsoft_oauth_enabled:
    oauth.register(
        name="microsoft",
        client_id=settings.microsoft_client_id,
        client_secret=settings.microsoft_client_secret,
        server_metadata_url="https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )


def get_google_client():
    """Get Google OAuth client if configured."""
    if not settings.google_oauth_enabled:
        return None
    return oauth.google


def get_microsoft_client():
    """Get Microsoft OAuth client if configured."""
    if not settings.microsoft_oauth_enabled:
        return None
    return oauth.microsoft
