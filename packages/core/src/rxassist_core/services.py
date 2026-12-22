"""Start what every entry point shares: the database, the search index and the models."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from rxassist_core.cache import Cache
from rxassist_core.config import Settings
from rxassist_core.database import create_engine
from rxassist_core.retrieval.cached_search import CachedSearcher
from rxassist_core.retrieval.embedding import BgeEmbedder
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.local_model import LocalModel, ModelNotAvailableError
from rxassist_core.retrieval.reranking import CrossEncoderReranker
from rxassist_core.retrieval.search import Searcher
from rxassist_core.retrieval.word_index import OpenSearchIndex

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Services:
    engine: AsyncEngine
    word_index: OpenSearchIndex
    searcher: Searcher
    cache: Cache


@asynccontextmanager
async def open_services(settings: Settings, *, read_only: bool = False) -> AsyncIterator[Services]:
    engine = create_engine(settings, read_only=read_only)
    word_index = OpenSearchIndex(settings)
    embedder, reranker = BgeEmbedder(settings), CrossEncoderReranker(settings)
    cache = Cache(settings)
    searcher = CachedSearcher(
        embedder,
        word_index,
        reranker,
        index_version(settings),
        f"{settings.reranker_model}@{settings.reranker_revision}",
        cache,
    )
    # Runs in the background, so that everything else is available immediately.
    loading = asyncio.create_task(_preload(embedder, reranker)) if settings.preload_model else None
    try:
        if loading and settings.wait_for_models:
            await loading
        yield Services(engine, word_index, searcher, cache)
    finally:
        if loading:
            await loading
        await cache.close()
        await word_index.close()
        await engine.dispose()


async def _preload(*models: LocalModel[Any]) -> None:
    for model in models:
        try:
            await asyncio.to_thread(model.load)
        except ModelNotAvailableError as error:
            logger.warning("Search is limited. %s", error)
