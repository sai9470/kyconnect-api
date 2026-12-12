from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "KyConnect API"
    env: str = "development"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14
    database_url: str = "sqlite:///./kyconnect.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3100"

    email_provider: str = "stub"
    linkedin_oauth_enabled: bool = False
    s3_enabled: bool = False
    stripe_enabled: bool = False
    idv_enabled: bool = False
    realtime_chat_enabled: bool = False

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
