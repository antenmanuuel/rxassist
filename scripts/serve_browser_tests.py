"""Run the API for the browser tests in frontend/e2e, with two made-up labels.

The database is a new container that disappears afterwards. Nothing here reads .env, calls a
model or needs the search models.
"""

import asyncio
import logging
import os
import signal
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import FrameType

import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

ROOT = Path(__file__).parents[1]
# The helpers that the Python tests use as well.
sys.path[:0] = [str(ROOT), str(ROOT / "packages/core/tests")]

from conftest import POSTGRES_IMAGE  # noqa: E402
from search_data import FIRST, SECOND, WordEmbedder, label  # noqa: E402

from rxassist_api.main import create_app  # noqa: E402
from rxassist_core.config import get_settings  # noqa: E402
from rxassist_core.models import Label, Section  # noqa: E402
from rxassist_core.retrieval.indexing import index_labels, index_version  # noqa: E402
from rxassist_core.retrieval.search import Searcher  # noqa: E402

PORT = 8100
NOTHING_LISTENS = "127.0.0.1:1"


class SharedWords:
    """Puts passages first that share more words with the question."""

    def score(self, question: str, passages: list[str]) -> list[float]:
        asked = set(question.lower().split())
        return [float(len(asked & set(passage.lower().split()))) for passage in passages]


def sections(warning: str) -> list[Section]:
    return [
        Section(position=1, depth=0, loinc_code="34067-9", title="USES", text="For testing."),
        Section(position=2, depth=0, loinc_code="34071-1", title="WARNINGS", text=warning),
        Section(
            position=3, depth=0, loinc_code="44425-7", title="STORAGE", text="Keep the box dry."
        ),
    ]


async def add_labels(database: str) -> None:
    engine = create_async_engine(database)
    alpha, beta = Label(set_id=FIRST), Label(set_id=SECOND)
    async with AsyncSession(engine) as session, session.begin():
        session.add_all(
            [
                label(FIRST, 1, "Alpha", sections("A rash is rare."), alpha),
                label(FIRST, 2, "Alpha", sections("A rash is common."), alpha),
                label(SECOND, 1, "Beta", sections("May cause sleepiness."), beta),
            ]
        )
    await index_labels(engine, WordEmbedder(), get_settings())
    await engine.dispose()


def create_test_app() -> FastAPI:
    app = create_app()
    start = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with start(app):
            app.state.searcher = Searcher(
                WordEmbedder(), app.state.word_index, SharedWords(), index_version(get_settings())
            )
            yield

    app.router.lifespan_context = lifespan
    return app


def stop(number: int, frame: FrameType | None) -> None:
    raise SystemExit(0)


def main() -> None:
    # Before the server has its own way to stop, so that the container is always removed.
    signal.signal(signal.SIGTERM, stop)
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        database = postgres.get_connection_url()
        os.environ |= {
            "RXASSIST_ENVIRONMENT": "test",
            "RXASSIST_DATABASE_URL": database,
            "RXASSIST_PRELOAD_MODEL": "false",
            "RXASSIST_OPENSEARCH_URL": f"http://{NOTHING_LISTENS}",
            "RXASSIST_REDIS_URL": f"redis://{NOTHING_LISTENS}/0",
            "RXASSIST_ANTHROPIC_API_KEY": "",
            "RXASSIST_OPENAI_API_KEY": "",
            "RXASSIST_GOOGLE_API_KEY": "",
            "RXASSIST_ANSWER_MODEL": "",
        }
        command.upgrade(Config(ROOT / "packages/core/alembic.ini"), "head")
        # OpenSearch is off on purpose, so its warnings would only hide real problems.
        logging.getLogger("opensearch").setLevel(logging.CRITICAL)
        asyncio.run(add_labels(database))
        uvicorn.run(create_test_app(), port=PORT, access_log=False)


if __name__ == "__main__":
    main()
