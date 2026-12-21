from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RXASSIST_",
        env_file=".env",
        extra="ignore",
        # Validation errors must not print the database password.
        hide_input_in_errors=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()
