"""Application configuration settings for ShiftShield backend."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings with safe local defaults."""

    app_env: str = "development"
    app_name: str = "ShiftShield API"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./shiftshield_dev.db"
    redis_url: str = "redis://localhost:6379/0"
    auth_secret_key: str = "dev-only-change-me-in-production"
    auth_token_ttl_seconds: int = 86400
    payout_provider_mode: str = "mock"
    default_currency: str = "INR"
    llm_provider: str = "deterministic_fallback"
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    speech_provider: str = "unconfigured"
    sarvam_api_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
