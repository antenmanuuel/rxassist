"""Fixtures shared by every Python package."""

import asyncio
from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from rxassist_core.config import get_settings

# Keep in step with docker-compose.yml
POSTGRES_IMAGE = "pgvector/pgvector:1.0.0-pg18"

# Nothing listens on port 1, so connections are refused immediately.
UNREACHABLE_DATABASE = "postgresql+asyncpg://user:not-a-real-password@127.0.0.1:1/none"


@pytest.fixture(autouse=True)
def settings_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("RXASSIST_ENVIRONMENT", "test")
    monkeypatch.setenv("RXASSIST_DATABASE_URL", UNREACHABLE_DATABASE)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def use_database(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    def use(url: str) -> None:
        monkeypatch.setenv("RXASSIST_DATABASE_URL", url)
        get_settings.cache_clear()

    return use


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(Path(__file__).parent / "packages/core/alembic.ini")


@pytest.fixture(scope="session")
def postgres_server() -> Iterator[str]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture
def empty_database(postgres_server: str) -> str:
    """A new database for one test, without any tables."""
    name = f"test_{uuid4().hex}"

    async def create() -> None:
        engine = create_async_engine(postgres_server, isolation_level="AUTOCOMMIT")
        async with engine.connect() as connection:
            await connection.execute(text(f"CREATE DATABASE {name}"))
        await engine.dispose()

    asyncio.run(create())
    return make_url(postgres_server).set(database=name).render_as_string(hide_password=False)


@pytest.fixture
def database(
    empty_database: str, use_database: Callable[[str], None], alembic_config: Config
) -> str:
    """A new database for one test, with all migrations applied and settings using it."""
    use_database(empty_database)
    command.upgrade(alembic_config, "head")
    return empty_database
