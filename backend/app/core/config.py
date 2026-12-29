from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "Shoonya Algo Trading Terminal"
    app_env: Literal["development", "test", "production"] = "development"
    app_secret_key: str = Field(default="unsafe-development-only-change-me", min_length=24)
    admin_api_token: str | None = None
    encryption_key: str | None = None
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/shoonya_algo"
    redis_url: str = "redis://localhost:6379/0"
    frontend_url: str = "http://localhost:3000"
    market_timezone: str = "Asia/Kolkata"
    engine_start_time: str = "09:00"
    market_start_time: str = "09:15"
    market_end_time: str = "15:30"
    trading_mode: Literal["PAPER"] = "PAPER"
    live_trading_enabled: bool = False
    shoonya_user_id: str | None = None
    shoonya_client_id: str | None = None
    shoonya_secret_code: str | None = None
    shoonya_api_key: str | None = None
    shoonya_vendor_code: str | None = None
    shoonya_imei: str | None = None
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
