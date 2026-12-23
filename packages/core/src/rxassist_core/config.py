from decimal import Decimal
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

type Effort = Literal["low", "medium", "high"]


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

    # Keeps slow search results for a while. Search also works without it.
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    search_cache_seconds: int = Field(default=3600, ge=1, le=86400)

    # Without a key, everything works except written answers and the assistant. One is enough.
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    # Its name decides which key is used. If it is empty, the key decides: see below.
    answer_model: str = ""
    answer_effort: Effort = "low"
    # Includes thinking. Also the most that one answer can cost.
    answer_max_tokens: int = Field(default=8000, ge=1024, le=32000)
    # Counts every model call since the start of the month, in UTC.
    monthly_spending_limit_usd: Decimal = Field(default=Decimal(5), ge=0)

    # Protects the MCP server when it runs over HTTP. Not needed for local assistants.
    mcp_token: SecretStr | None = Field(default=None, min_length=32)

    # Loading takes seconds, so the API does it at startup and not for the first question.
    preload_model: bool = True
    # Accept requests only when the models are loaded. The public version uses it, so that visitors
    # never meet a search that is still starting.
    wait_for_models: bool = False

    @model_validator(mode="after")
    def choose_model(self) -> Self:
        """Use the company whose key is set. Claude comes first, because we measured it."""
        if not self.answer_model:
            if self.openai_api_key and not self.anthropic_api_key:
                self.answer_model = "gpt-6.2-sol"
            elif self.google_api_key and not self.anthropic_api_key:
                self.answer_model = "gemini-3.8-flash"
            else:
                # Same measured quality as Opus 5.6 on our questions, at half the price.
                self.answer_model = "claude-sonnet-5-6"
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
