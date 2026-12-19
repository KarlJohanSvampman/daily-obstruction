from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = 'The Daily Obstruction'
    app_env: str = 'development'
    log_level: str = 'INFO'
    database_url: str = 'postgresql+psycopg://obstruction:obstruction_dev_only@db:5432/obstruction'
    redis_url: str = 'redis://redis:6379/0'
    ai_api_base_url: str = ''
    ai_api_key: str = ''
    ai_model: str = ''
    ai_timeout_seconds: int = 90
    institutional_source_refresh_hours: int = 24
    institutional_source_retry_hours: int = 6
    institutional_source_fetches_per_cycle: int = 10

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
