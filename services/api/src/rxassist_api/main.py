import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from rxassist_api.health import router as health_router
from rxassist_api.labels import router as labels_router
from rxassist_api.search import router as search_router
from rxassist_api.version import VERSION
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.retrieval.embedding import BgeEmbedder
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.local_model import LocalModel, ModelNotAvailableError
from rxassist_core.retrieval.reranking import CrossEncoderReranker
from rxassist_core.retrieval.search import Searcher
from rxassist_core.retrieval.word_index import OpenSearchIndex

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    engine = create_engine(settings)
    app.state.engine = engine
    app.state.word_index = word_index = OpenSearchIndex(settings)
    embedder, reranker = BgeEmbedder(settings), CrossEncoderReranker(settings)
    app.state.searcher = Searcher(embedder, word_index, reranker, index_version(settings))
    # Runs in the background, so that everything else is available immediately.
    loading = asyncio.create_task(_preload(embedder, reranker)) if settings.preload_model else None
    try:
        yield
    finally:
        if loading:
            await loading
        await word_index.close()
        await engine.dispose()


async def _preload(*models: LocalModel[Any]) -> None:
    for model in models:
        try:
            await asyncio.to_thread(model.load)
        except ModelNotAvailableError as error:
            logger.warning("Search is limited. %s", error)


def create_app() -> FastAPI:
    # Read settings now so that invalid configuration stops startup instead of
    # failing the first request.
    get_settings()

    app = FastAPI(
        title="RxAssist API",
        version=VERSION,
        description=(
            "Search and verification of public medication documentation. "
            "For educational use only; not medical advice."
        ),
        lifespan=lifespan,
    )
    app.include_router(health_router)
    app.include_router(labels_router)
    app.include_router(search_router)
    return app
