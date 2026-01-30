from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    environment: str = "development"  # "development" or "production"
    database_url: str = (
        "postgresql+asyncpg://pitchdb:pitchdb@localhost:5432/pitchdb"  # Local dev only
    )
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    run_backfill: bool = False
    backfill_start_year: int = 2015
    daily_update_cron: str = "0 6 * * *"
    gap_check_cron: str = "0 3 * * 0"

    # OAuth settings
    google_client_id: str = ""
    google_client_secret: str = ""
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""

    # Session settings
    session_secret: str = ""
    session_expire_hours: int = 24 * 7  # 1 week

    # Base URL for OAuth callbacks
    base_url: str = "http://localhost:8000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @model_validator(mode="after")
    def _rewrite_db_url(self):
        """Rewrite postgres:// to postgresql+asyncpg:// for RDS compatibility."""
        url = self.database_url
        if url.startswith("postgres://"):
            self.database_url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            self.database_url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return self

    @model_validator(mode="after")
    def _check_production_credentials(self):
        """Refuse to start in production with default database credentials."""
        if self.environment == "production":
            if "pitchdb:pitchdb@" in self.database_url:
                raise ValueError(
                    "Default database credentials detected in production. "
                    "Set DATABASE_URL with secure credentials."
                )
        return self

    @property
    def google_oauth_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def microsoft_oauth_enabled(self) -> bool:
        return bool(self.microsoft_client_id and self.microsoft_client_secret)


settings = Settings()
