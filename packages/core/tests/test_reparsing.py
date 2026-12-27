import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import selectinload, undefer
from test_ingestion import SET_ID, FakeSources, as_version

from rxassist_core.ingestion import LabelIngestor
from rxassist_core.models import Chunk, LabelVersion, Product, Section
from rxassist_core.reparsing import ReparseResult, Status, reparse_labels
from rxassist_core.retrieval.embedding import EMBEDDING_DIMENSIONS
from rxassist_core.sources.dailymed import DailyMed
from rxassist_core.sources.http import SourceClient
from rxassist_core.sources.rxnorm import RxNorm

pytestmark = pytest.mark.integration

Reparse = Callable[[bool], Awaitable[list[ReparseResult]]]


def with_stored_labels[T](
    database: str, use: Callable[[AsyncEngine, Reparse, list[str]], Awaitable[T]]
) -> T:
    """Store versions 2 and 3 of a label, and list the requests made after that."""

    async def main() -> T:
        sources = FakeSources()
        sources.versions[2] = as_version(2)
        requests: list[str] = []

        def answer(request: httpx.Request) -> httpx.Response:
            requests.append(request.url.path)
            return sources(request)

        engine = create_async_engine(database)
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
            http = SourceClient(client, min_interval=0)
            await LabelIngestor(engine, DailyMed(http), RxNorm(http)).ingest_label(
                SET_ID, previous=1
            )
            requests.clear()

            async def reparse(apply: bool) -> list[ReparseResult]:
                # A new client, because RxNorm remembers what it has already looked up.
                return [item async for item in reparse_labels(engine, RxNorm(http), apply=apply)]

            result = await use(engine, reparse, requests)
        await engine.dispose()
        return result

    return asyncio.run(main())


async def change(engine: AsyncEngine, *statements: Any) -> None:
    async with AsyncSession(engine) as session, session.begin():
        for statement in statements:
            await session.execute(statement)


async def stored(engine: AsyncEngine) -> list[LabelVersion]:
    async with AsyncSession(engine) as session:
        found = await session.scalars(
            select(LabelVersion)
            .order_by(LabelVersion.version)
            .options(
                undefer(LabelVersion.source_xml),
                selectinload(LabelVersion.sections),
                selectinload(LabelVersion.products).selectinload(Product.medications),
            )
        )
        return list(found)


def contents(version: LabelVersion) -> tuple[object, ...]:
    return (
        (version.id, version.title, version.source_xml, version.content_hash),
        version.retrieved_at,
        [(item.position, item.number, item.title, item.text) for item in version.sections],
        [
            (item.position, item.name, item.strength, {m.name for m in item.medications})
            for item in version.products
        ],
    )


def older_parser(version: LabelVersion) -> list[Any]:
    """Make version 3 look as if a parser with mistakes had stored it."""
    first, last = version.sections[0], version.sections[-1]
    return [
        update(LabelVersion).where(LabelVersion.id == version.id).values(title="Wrong"),
        update(Section).where(Section.id == first.id).values(text="• • Wrong"),
        # A section that the older parser put in the wrong place.
        update(Section).where(Section.id == last.id).values(position=99),
        update(Product).where(Product.id == version.products[0].id).values(strength="0 mg"),
    ]


def test_labels_that_the_parser_reads_the_same_way_are_left_alone(database: str) -> None:
    async def use(
        engine: AsyncEngine, reparse: Reparse, requests: list[str]
    ) -> tuple[list[Status], list[int], list[int], list[str]]:
        before = [section.id for item in await stored(engine) for section in item.sections]
        results = await reparse(True)
        after = [section.id for item in await stored(engine) for section in item.sections]
        return [result.status for result in results], before, after, requests

    statuses, before, after, requests = with_stored_labels(database, use)
    assert statuses == ["same", "same"]
    assert before == after
    assert requests == []


def test_differences_are_only_reported_unless_asked(database: str) -> None:
    async def use(
        engine: AsyncEngine, reparse: Reparse, requests: list[str]
    ) -> tuple[list[ReparseResult], bool, list[str]]:
        await change(engine, *older_parser((await stored(engine))[1]))
        before = [contents(item) for item in await stored(engine)]
        results = await reparse(False)
        return results, before == [contents(item) for item in await stored(engine)], requests

    results, unchanged, requests = with_stored_labels(database, use)
    different = [result for result in results if result.status != "same"]
    assert [(item.version, item.status) for item in different] == [(3, "different")]
    assert different[0].detail == (
        "title, products: 1 changed (2 before, 2 now), sections: 3 changed (5 before, 5 now)"
    )
    assert unchanged
    assert requests == []


def test_applying_restores_what_the_document_says(database: str) -> None:
    async def use(
        engine: AsyncEngine, reparse: Reparse, requests: list[str]
    ) -> tuple[list[object], list[object], list[Status], list[Status]]:
        right = await stored(engine)
        # Each version is prepared for search.
        async with AsyncSession(engine) as session, session.begin():
            session.add_all(
                Chunk(
                    section_id=item.sections[0].id,
                    position=1,
                    start_offset=0,
                    end_offset=1,
                    context="",
                    text="a",
                    embedding=[0.0] * EMBEDDING_DIMENSIONS,
                    index_version="test",
                )
                for item in right
            )
        await change(engine, *older_parser(right[1]))
        first = [result.status for result in await reparse(True)]
        second = [result.status for result in await reparse(True)]
        async with AsyncSession(engine) as session:
            indexed = await session.scalars(
                select(Section.label_version_id).join(Chunk, Chunk.section_id == Section.id)
            )
            left = set(indexed)
        now = await stored(engine)
        assert left == {right[0].id}, "only the updated version has to be indexed again"
        return [contents(item) for item in right], [contents(item) for item in now], first, second

    right, now, first, second = with_stored_labels(database, use)
    # The ID, the document and the date of retrieval stay the same as well.
    assert now == right
    assert sorted(first) == ["same", "updated"]
    assert second == ["same", "same"]


def test_a_changed_document_is_reported_and_not_used(database: str) -> None:
    async def use(
        engine: AsyncEngine, reparse: Reparse, requests: list[str]
    ) -> tuple[list[ReparseResult], bool]:
        version = (await stored(engine))[1]
        await change(
            engine,
            update(LabelVersion)
            .where(LabelVersion.id == version.id)
            .values(source_xml=version.source_xml.replace(b"below 30", b"below 45")),
        )
        before = [contents(item) for item in await stored(engine)]
        results = await reparse(True)
        return results, before == [contents(item) for item in await stored(engine)]

    results, unchanged = with_stored_labels(database, use)
    failed = [result for result in results if result.status == "failed"]
    assert [(item.version, item.detail) for item in failed] == [
        (3, "The stored document does not match its checksum")
    ]
    assert [result.status for result in results if result.version == 2] == ["same"]
    assert unchanged


def test_nothing_changes_when_rxnorm_cannot_be_reached(database: str) -> None:
    async def main() -> tuple[list[Status], bool]:
        engine = create_async_engine(database)
        await change(engine, *older_parser((await stored(engine))[1]))
        before = [contents(item) for item in await stored(engine)]
        transport = httpx.MockTransport(lambda request: httpx.Response(404))
        async with httpx.AsyncClient(transport=transport) as client:
            rxnorm = RxNorm(SourceClient(client, min_interval=0))
            statuses = [
                result.status async for result in reparse_labels(engine, rxnorm, apply=True)
            ]
        after = [contents(item) for item in await stored(engine)]
        await engine.dispose()
        return statuses, before == after

    async def nothing(engine: AsyncEngine, reparse: Reparse, requests: list[str]) -> None:
        return None

    with_stored_labels(database, nothing)
    statuses, unchanged = asyncio.run(main())
    assert sorted(statuses) == ["failed", "same"]
    assert unchanged
