from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "Personal Finance App"
    secret_key: str = "change-me"
    database_url: str = "sqlite:///data/prod-copy.db"
    session_secure: bool = False
    timezone: str = "Asia/Ho_Chi_Minh"
    default_reminder_time: str = "21:00"
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_claims_email: str = ""
    backup_dir: str = "data/backups"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
