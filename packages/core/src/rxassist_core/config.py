from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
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

    # Changing any of these makes rxassist-index rebuild the search index.
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_revision: str = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
    # The model reads 512 tokens at most, and the headings above a passage need room too.
    chunk_tokens: int = Field(default=256, ge=32, le=384)
    # Reads the question and a passage together, to put the best candidates first.
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    reranker_revision: str = "233902d25c440f23af6f7d6e94d2946bac0bee0a"

    opensearch_url: str = "http://localhost:9200"
    opensearch_index: str = "rxassist-chunks"

    # Loading takes seconds, so the API does it at startup and not for the first question.
    preload_model: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
