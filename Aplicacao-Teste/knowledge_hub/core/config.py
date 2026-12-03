from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    environment: Literal["dev", "test", "prod"] = "dev"
    db_connect_timeout: int = Field(5, ge=1, le=30)
    db_read_timeout: int = Field(10, ge=1, le=300)
    health_db_timeout: float = Field(2, gt=0, le=10)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
