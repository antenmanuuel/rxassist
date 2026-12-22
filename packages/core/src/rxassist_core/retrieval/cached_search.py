"""Keep the results of slow searches for a short time, shared by every copy of the API."""

import hashlib
import json
from collections.abc import Collection
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from rxassist_core.cache import Cache
from rxassist_core.models import Chunk, LabelVersion
from rxassist_core.retrieval.embedding import Embedder
from rxassist_core.retrieval.reranking import Reranker
from rxassist_core.retrieval.search import (
    NARROW_CANDIDATES,
    NARROW_LIMIT,
    RERANK_CANDIDATES,
    Searcher,
    SearchMethod,
    SearchOutcome,
)
from rxassist_core.retrieval.word_index import WordIndex

OUTCOME = TypeAdapter(SearchOutcome)


class CachedSearcher(Searcher):
    def __init__(
        self,
        embedder: Embedder,
        word_index: WordIndex,
        reranker: Reranker,
        index_version: str,
        reranker_version: str,
        cache: Cache,
    ) -> None:
        super().__init__(embedder, word_index, reranker, index_version)
        self._versions = [index_version, reranker_version]
        self._cache = cache

    async def search(
        self,
        session: AsyncSession,
        question: str,
        *,
        method: SearchMethod,
        set_id: UUID | None = None,
        match_medication: bool = True,
        label_ids: Collection[int] | None = None,
        limit: int = 5,
    ) -> SearchOutcome:
        async def compute() -> SearchOutcome:
            return await super(CachedSearcher, self).search(
                session,
                question,
                method=method,
                set_id=set_id,
                match_medication=match_medication,
                label_ids=label_ids,
                limit=limit,
            )

        # Only reranking is slow. The other methods take about as long as asking Redis.
        if method is not SearchMethod.RERANKED:
            return await compute()

        async def compute_bytes() -> tuple[bytes, bool]:
            outcome = await compute()
            # Without OpenSearch the results are worse. They must not stay when it is back.
            return OUTCOME.dump_json(outcome), outcome.complete

        # Everything that can change the result. The models and OpenSearch ignore upper case.
        parts = [
            " ".join(question.lower().split()),
            str(set_id),
            match_medication,
            None if label_ids is None else sorted(label_ids),
            limit,
            # So that changing how much is reranked does not return older results.
            [RERANK_CANDIDATES, NARROW_CANDIDATES, NARROW_LIMIT],
            *self._versions,
            *await _newest_rows(session),
        ]
        # The question can be about someone's health, so Redis gets a hash and not the text.
        name = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
        return OUTCOME.validate_json(await self._cache.get_or_compute(name, compute_bytes))


async def _newest_rows(session: AsyncSession) -> list[int]:
    """Changes whenever a label version is added or prepared again for search."""
    row = (
        await session.execute(
            select(
                select(func.coalesce(func.max(LabelVersion.id), 0)).scalar_subquery(),
                select(func.coalesce(func.max(Chunk.id), 0)).scalar_subquery(),
            )
        )
    ).one()
    return list(row)
