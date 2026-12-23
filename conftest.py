"""Fixtures shared by every Python package."""

import asyncio
from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from search_data import add_indexed_labels
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy, LogMessageWaitStrategy

from rxassist_core.config import get_settings

# Keep in step with docker-compose.yml
POSTGRES_IMAGE = "pgvector/pgvector:1.0.0-pg18"

OPENSEARCH_IMAGE = "opensearchproject/opensearch:3.10.1"
REDIS_IMAGE = "redis:8.12.2-alpine"

# Nothing listens on port 1, so connections are refused immediately.
UNREACHABLE_DATABASE = "postgresql+asyncpg://user:not-a-real-password@127.0.0.1:1/none"


@pytest.fixture(autouse=True)
def settings_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("RXASSIST_ENVIRONMENT", "test")
    monkeypatch.setenv("RXASSIST_DATABASE_URL", UNREACHABLE_DATABASE)
    monkeypatch.setenv("RXASSIST_PRELOAD_MODEL", "false")
    monkeypatch.setenv("RXASSIST_OPENSEARCH_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("RXASSIST_REDIS_URL", "redis://127.0.0.1:1/0")
    # Tests must never spend money, even if .env holds keys.
    for company in ("ANTHROPIC", "OPENAI", "GOOGLE"):
        monkeypatch.setenv(f"RXASSIST_{company}_API_KEY", "")
    monkeypatch.setenv("RXASSIST_ANSWER_MODEL", "")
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


@pytest.fixture(scope="session")
def opensearch() -> Iterator[str]:
    container = (
        DockerContainer(OPENSEARCH_IMAGE)
        .with_env("discovery.type", "single-node")
        .with_env("DISABLE_SECURITY_PLUGIN", "true")
        .with_env("DISABLE_INSTALL_DEMO_CONFIG", "true")
        .with_env("OPENSEARCH_JAVA_OPTS", "-Xms512m -Xmx512m")
        .with_exposed_ports(9200)
        .waiting_for(HttpWaitStrategy(9200, "/_cluster/health"))
    )
    with container:
        yield f"http://{container.get_container_host_ip()}:{container.get_exposed_port(9200)}"


@pytest.fixture(scope="session")
def redis_server() -> Iterator[str]:
    container = (
        DockerContainer(REDIS_IMAGE)
        .with_exposed_ports(6379)
        .waiting_for(LogMessageWaitStrategy("Ready to accept connections"))
    )
    with container:
        yield f"redis://{container.get_container_host_ip()}:{container.get_exposed_port(6379)}/0"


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


@pytest.fixture
def indexed_database(database: str) -> str:
    """A database with the example labels, prepared for search."""

    async def add() -> None:
        engine = create_async_engine(database)
        await add_indexed_labels(engine)
        await engine.dispose()

    asyncio.run(add())
    return database
