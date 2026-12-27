import asyncio
from collections.abc import Awaitable, Callable, Collection, Sequence
from uuid import UUID

import pytest
from search_data import FIRST, SECOND, WordEmbedder, add_labels
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from rxassist_core.config import Settings
from rxassist_core.models import Chunk, Section
from rxassist_core.retrieval.indexing import index_labels, index_version
from rxassist_core.retrieval.search import (
    IndexNotReadyError,
    Passage,
    Searcher,
    SearchMethod,
    SearchOutcome,
)
from rxassist_core.retrieval.word_index import Candidate, WordSearchUnavailableError

pytestmark = pytest.mark.integration


class FixedWordIndex:
    """Returns the given results. None means that OpenSearch is down."""

    def __init__(self, results: list[Candidate] | None) -> None:
        self.results = results

    async def search(
        self, question: str, *, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]:
        if self.results is None:
            raise WordSearchUnavailableError("off")
        return self.results


class ShortestFirst:
    def score(self, question: str, passages: list[str]) -> list[float]:
        return [-float(len(passage)) for passage in passages]


def searcher(results: list[Candidate] | None = None) -> Searcher:
    return Searcher(
        WordEmbedder(), FixedWordIndex(results), ShortestFirst(), index_version(Settings())
    )


def run[T](database: str, use: Callable[[AsyncEngine, AsyncSession], Awaitable[T]]) -> T:
    async def main() -> T:
        engine = create_async_engine(database)
        try:
            await add_labels(engine)
            async with AsyncSession(engine) as session:
                return await use(engine, session)
        finally:
            await engine.dispose()

    return asyncio.run(main())


async def search(
    session: AsyncSession, question: str, method: SearchMethod, set_id: UUID | None = None
) -> list[Passage]:
    outcome = await searcher().search(session, question, method=method, set_id=set_id)
    return outcome.passages


@pytest.mark.parametrize(
    "method", [SearchMethod.KEYWORD, SearchMethod.SEMANTIC, SearchMethod.HYBRID]
)
def test_search_returns_one_passage_per_current_section(
    database: str, method: SearchMethod
) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> list[Passage]:
        await index_labels(engine, WordEmbedder(), Settings())
        return await search(session, "Which rash?", method)

    passages = run(database, use)
    keys = [(passage.set_id, passage.version, passage.section_position) for passage in passages]

    assert set(keys[:2]) == {(FIRST, 2, 2), (SECOND, 1, 1)}
    assert len(keys) == len(set(keys))
    assert all("Old" not in passage.text for passage in passages)
    assert [passage.score for passage in passages] == sorted(
        (passage.score for passage in passages), reverse=True
    )


def test_untitled_sections_carry_the_headings_above_them(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> list[Passage]:
        await index_labels(engine, WordEmbedder(), Settings())
        return await search(session, "warnings", SearchMethod.KEYWORD)

    [passage] = run(database, use)
    assert passage.context == "Alpha (Alphaine) > 5 WARNINGS"


def test_offsets_lead_back_to_the_section_text(database: str) -> None:
    async def use(
        engine: AsyncEngine, session: AsyncSession
    ) -> Sequence[tuple[str, str, int, int]]:
        await index_labels(engine, WordEmbedder(), Settings())
        rows = await session.execute(
            select(Section.text, Chunk.text, Chunk.start_offset, Chunk.end_offset).join(
                Section, Section.id == Chunk.section_id
            )
        )
        return list(rows)

    rows = run(database, use)
    assert len(rows) > 5
    assert all(section[start:end] == chunk for section, chunk, start, end in rows)


def test_a_search_can_be_limited_to_one_label(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> list[Passage]:
        await index_labels(engine, WordEmbedder(), Settings())
        return await search(session, "rash", SearchMethod.SEMANTIC, SECOND)

    assert {passage.set_id for passage in run(database, use)} == {SECOND}


def test_indexing_again_only_happens_when_settings_change(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> tuple[list[int], set[str]]:
        smaller = Settings(chunk_tokens=64)
        counts = [
            await index_labels(engine, WordEmbedder(), settings)
            for settings in (Settings(), Settings(), smaller)
        ]
        return counts, set(await session.scalars(select(Chunk.index_version)))

    counts, versions = run(database, use)
    assert counts == [3, 0, 3]
    assert versions == {index_version(Settings(chunk_tokens=64))}


def test_searching_without_an_index_says_what_to_do(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> None:
        await search(session, "rash", SearchMethod.KEYWORD)

    with pytest.raises(IndexNotReadyError, match="rxassist-index"):
        run(database, use)


@pytest.mark.parametrize("question", ["the of and", "' | & ! <-> :*", "%"])
def test_unusual_questions_are_safe(database: str, question: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> tuple[list[Passage], int]:
        await index_labels(engine, WordEmbedder(), Settings())
        found = await search(session, question, SearchMethod.KEYWORD)
        return found, await session.scalar(select(func.count()).select_from(Chunk)) or 0

    found, chunks = run(database, use)
    assert found == []
    assert chunks > 0


def test_the_reranker_decides_the_final_order(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> list[Passage]:
        await index_labels(engine, WordEmbedder(), Settings())
        return await search(session, "rash", SearchMethod.RERANKED)

    lengths = [len(f"{item.context}{item.text}") for item in run(database, use)]
    assert len(lengths) == 3
    assert lengths == sorted(lengths)


@pytest.mark.parametrize("name", ["Beta", "betaine", "betiane"])
def test_a_named_medication_limits_the_search_to_its_labels(database: str, name: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> list[SearchOutcome]:
        await index_labels(engine, WordEmbedder(), Settings())
        return [
            await searcher().search(
                session,
                f"Does {name} cause a rash?",
                method=SearchMethod.HYBRID,
                match_medication=on,
            )
            for on in (True, False)
        ]

    limited, everything = run(database, use)
    assert limited.medications == ["Betaine"]
    assert {item.set_id for item in limited.passages} == {SECOND}
    assert everything.medications == []
    assert {item.set_id for item in everything.passages} == {FIRST, SECOND}


def test_search_by_meaning_continues_when_opensearch_is_down(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> SearchOutcome:
        await index_labels(engine, WordEmbedder(), Settings())
        with pytest.raises(WordSearchUnavailableError):
            await search(session, "rash", SearchMethod.BM25)
        return await searcher().search(session, "rash", method=SearchMethod.HYBRID)

    outcome = run(database, use)
    assert not outcome.complete
    assert len(outcome.passages) == 3


def test_results_that_are_no_longer_stored_are_left_out(database: str) -> None:
    async def use(engine: AsyncEngine, session: AsyncSession) -> SearchOutcome:
        await index_labels(engine, WordEmbedder(), Settings())
        old = await session.scalar(select(Chunk).where(Chunk.text.contains("Old")))
        assert old is not None
        stale = [Candidate(999_999, 999_999, 9.0), Candidate(old.id, old.section_id, 8.0)]
        return await searcher(stale).search(session, "rash", method=SearchMethod.BM25)

    outcome = run(database, use)
    assert outcome.passages == []
