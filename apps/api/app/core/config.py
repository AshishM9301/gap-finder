from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings. Names match `.env.example`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "gap-finder-api"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    environment: str = "development"

    database_url: str = "postgresql+asyncpg://gapfinder:gapfinder@postgres:5432/gapfinder"
    redis_url: str = "redis://redis:6379/0"
    ai_service_url: str = "http://ai:8001"
    allowed_origins: str = "http://localhost:3000"
    session_ttl_seconds: int = 1800
    session_max_seconds: int = 7200
    session_cookie_name: str = "gapfinder_session"
    max_upload_bytes: int = 10 * 1024 * 1024
    janitor_interval_seconds: int = 60
    data_dir: str = "./data"

    # How long /health and /ready wait for Postgres/Redis before reporting a failure.
    dependency_timeout_seconds: float = 2.5

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def cookie_secure(self) -> bool:
        # Secure cookies require HTTPS; localhost dev runs plain HTTP.
        return self.environment.strip().lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
