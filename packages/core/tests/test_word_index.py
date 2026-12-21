import asyncio
from collections.abc import Awaitable, Callable
from uuid import uuid4

import pytest
from opensearchpy import AsyncOpenSearch
from search_data import SECOND, add_indexed_labels
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from rxassist_core.config import Settings
from rxassist_core.models import Chunk, Label, Section
from rxassist_core.retrieval.word_index import OpenSearchIndex, WordSearchUnavailableError

pytestmark = pytest.mark.integration


def run[T](
    database: str, opensearch: str, use: Callable[[AsyncEngine, OpenSearchIndex], Awaitable[T]]
) -> T:
    async def main() -> T:
        engine = create_async_engine(database)
        settings = Settings(opensearch_url=opensearch, opensearch_index=f"test-{uuid4().hex}")
        index = OpenSearchIndex(settings)
        try:
            return await use(engine, index)
        finally:
            await index.close()
            await engine.dispose()

    return asyncio.run(main())


async def sections(engine: AsyncEngine) -> dict[int, str]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(select(Section.id, Section.text))
        return {row.id: row.text for row in rows}


def test_current_passages_are_found_by_stem_and_limited_by_label(
    database: str, opensearch: str
) -> None:
    async def use(engine: AsyncEngine, index: OpenSearchIndex) -> None:
        await add_indexed_labels(engine)
        copied = await index.rebuild(engine)
        texts = await sections(engine)
        async with AsyncSession(engine) as session:
            labels = {row.set_id: row.id for row in await session.scalars(select(Label))}

        found = await index.search("rashes?", label_ids=None, limit=10)
        only_second = await index.search("rash", label_ids={labels[SECOND]}, limit=10)

        assert copied > len(found) == len({item.section_id for item in found}) == 2
        assert all("Old" not in texts[item.section_id] for item in found)
        assert [texts[item.section_id] for item in only_second] == ["A rash is rare."]
        assert await index.search("rash", label_ids=set(), limit=10) == []

    run(database, opensearch, use)


def test_rebuilding_replaces_the_old_index(database: str, opensearch: str) -> None:
    async def use(engine: AsyncEngine, index: OpenSearchIndex) -> None:
        await add_indexed_labels(engine)
        await index.rebuild(engine)
        async with AsyncSession(engine) as session, session.begin():
            await session.execute(delete(Chunk).where(Chunk.text.contains("rare")))
        await index.rebuild(engine)

        assert await index.search("rare", label_ids=None, limit=10) == []
        client = AsyncOpenSearch(opensearch)
        names = await client.indices.get(index=f"{index._name}-*")
        await client.close()
        assert len(names) == 1

    run(database, opensearch, use)


def test_a_missing_index_says_what_to_do(database: str, opensearch: str) -> None:
    async def use(engine: AsyncEngine, index: OpenSearchIndex) -> None:
        assert not await index.is_available()
        with pytest.raises(WordSearchUnavailableError, match="rxassist-index"):
            await index.search("rash", label_ids=None, limit=5)

    run(database, opensearch, use)


def test_an_unreachable_service_does_not_reveal_the_question(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def main() -> None:
        index = OpenSearchIndex(Settings())
        try:
            assert not await index.is_available()
            with pytest.raises(WordSearchUnavailableError) as error:
                await index.search("private rash", label_ids=None, limit=5)
            assert "private" not in str(error.value)
        finally:
            await index.close()

    asyncio.run(main())
    assert "Word search failed" in caplog.text
    assert "private" not in caplog.text
