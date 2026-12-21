"""BM25 word search in OpenSearch. The index is a copy that can be rebuilt at any time."""

import logging
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

from opensearchpy import AsyncOpenSearch
from opensearchpy.exceptions import NotFoundError, OpenSearchException
from opensearchpy.helpers import async_bulk
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.catalog import current_version
from rxassist_core.config import Settings
from rxassist_core.models import Chunk, LabelVersion, Section

TIMEOUT_SECONDS = 3

logger = logging.getLogger(__name__)


class WordSearchUnavailableError(Exception):
    """OpenSearch cannot be used right now."""


@dataclass(frozen=True)
class Candidate:
    """A passage that may be shown, before its text is read from the database."""

    chunk_id: int
    section_id: int
    score: float


class WordIndex(Protocol):
    async def search(
        self, question: str, *, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]: ...


class OpenSearchIndex:
    def __init__(self, settings: Settings) -> None:
        self._name = settings.opensearch_index
        self._client = AsyncOpenSearch(
            settings.opensearch_url, timeout=TIMEOUT_SECONDS, max_retries=0
        )

    async def close(self) -> None:
        await self._client.close()

    async def is_available(self) -> bool:
        try:
            return bool(await self._client.indices.exists_alias(name=self._name))
        except OpenSearchException:
            return False

    async def search(
        self, question: str, *, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]:
        filters = [] if label_ids is None else [{"terms": {"label_id": sorted(label_ids)}}]
        body = {
            "query": {"bool": {"must": {"match": {"text": question}}, "filter": filters}},
            # One result for each section: its best passage.
            "collapse": {"field": "section_id"},
            "_source": ["section_id"],
            "size": limit,
        }
        try:
            response = await self._client.search(index=self._name, body=body)
        except NotFoundError as error:
            raise WordSearchUnavailableError(
                "Run rxassist-index to prepare the labels for word search."
            ) from error
        except OpenSearchException as error:
            # The error can repeat the question, so only its type is kept.
            logger.warning("Word search failed: %s", type(error).__name__)
            raise WordSearchUnavailableError("Word search is not available right now.") from None
        return [
            Candidate(int(hit["_id"]), hit["_source"]["section_id"], hit["_score"])
            for hit in response["hits"]["hits"]
        ]

    async def rebuild(self, engine: AsyncEngine) -> int:
        """Copy the passages of all current labels into a new index, then switch to it.

        Searches use the old index until the new one is complete.
        """
        async with AsyncSession(engine) as session:
            rows = (
                await session.execute(
                    select(
                        Chunk.id, Chunk.section_id, LabelVersion.label_id, Chunk.context, Chunk.text
                    )
                    .join(Section, Section.id == Chunk.section_id)
                    .join(LabelVersion, LabelVersion.id == Section.label_version_id)
                    .where(LabelVersion.version == current_version())
                )
            ).all()
        new = f"{self._name}-{uuid4().hex}"
        try:
            await self._client.indices.create(index=new, body=INDEX)
            await async_bulk(
                self._client,
                (
                    {
                        "_index": new,
                        "_id": chunk_id,
                        "section_id": section_id,
                        "label_id": label_id,
                        "text": f"{context}\n{text}",
                    }
                    for chunk_id, section_id, label_id, context, text in rows
                ),
                refresh=True,
                request_timeout=60,
            )
            old = await self._indexes_in_use()
            actions = [{"remove_index": {"index": name}} for name in old]
            await self._client.indices.update_aliases(
                body={"actions": [*actions, {"add": {"index": new, "alias": self._name}}]}
            )
        except OpenSearchException as error:
            raise WordSearchUnavailableError(
                f"OpenSearch could not be updated: {type(error).__name__}"
            ) from error
        return len(rows)

    async def _indexes_in_use(self) -> list[str]:
        try:
            return list(await self._client.indices.get_alias(name=self._name))
        except NotFoundError:
            return []


INDEX: dict[str, Any] = {
    "settings": {"number_of_shards": 1, "number_of_replicas": 0},
    "mappings": {
        "dynamic": "strict",
        "properties": {
            # OpenSearch scores text with BM25 unless told otherwise.
            "text": {"type": "text", "analyzer": "english"},
            "section_id": {"type": "integer"},
            "label_id": {"type": "integer"},
        },
    },
}
