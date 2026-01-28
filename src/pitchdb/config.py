from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://pitchdb:pitchdb@localhost:5432/pitchdb"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    run_backfill: bool = False
    backfill_start_year: int = 2015
    daily_update_cron: str = "0 6 * * *"
    gap_check_cron: str = "0 3 * * 0"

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


settings = Settings()
