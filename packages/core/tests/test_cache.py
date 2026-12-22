import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
import redis.asyncio as redis
from pydantic import SecretStr
from search_data import FIRST, WordEmbedder
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from rxassist_core import cache as cache_module
from rxassist_core.cache import Cache, CacheCounts
from rxassist_core.config import Settings
from rxassist_core.models import Chunk
from rxassist_core.retrieval.cached_search import CachedSearcher
from rxassist_core.retrieval.indexing import index_labels, index_version
from rxassist_core.retrieval.search import SearchMethod, SearchOutcome
from rxassist_core.retrieval.word_index import WordSearchUnavailableError

pytestmark = pytest.mark.integration


def with_caches(url: str, use: Callable[[Cache, Cache], Awaitable[Any]]) -> Any:
    """Two caches that share one empty Redis, like two copies of the API."""

    async def run() -> Any:
        client = redis.Redis.from_url(url)
        await client.flushdb()
        await client.aclose()
        first, second = (Cache(Settings(redis_url=SecretStr(url))) for _ in range(2))
        try:
            return await use(first, second)
        finally:
            await first.close()
            await second.close()

    return asyncio.run(run())


class Work:
    def __init__(self, value: bytes = b"value", may_store: bool = True) -> None:
        self.calls = 0
        self.result = value, may_store

    async def __call__(self) -> tuple[bytes, bool]:
        self.calls += 1
        await asyncio.sleep(0.05)
        return self.result


def test_many_callers_in_two_copies_cause_one_computation(redis_server: str) -> None:
    work = Work()

    async def use(first: Cache, second: Cache) -> CacheCounts | None:
        values = await asyncio.gather(
            *(cache.get_or_compute("same", work) for cache in [first, second] * 10)
        )
        assert values == [b"value"] * 20
        return await second.counts()

    assert with_caches(redis_server, use) == CacheCounts(hits=19, misses=1)
    assert work.calls == 1


def test_clearing_reaches_every_copy(redis_server: str) -> None:
    old, new = Work(b"old"), Work(b"new")

    async def use(first: Cache, second: Cache) -> bytes:
        await second.get_or_compute("label", old)
        assert await first.forget_all()
        return await second.get_or_compute("label", new)

    assert with_caches(redis_server, use) == b"new"


def test_a_value_computed_before_clearing_is_not_used_afterwards(redis_server: str) -> None:
    async def use(first: Cache, second: Cache) -> bytes:
        async def slow() -> tuple[bytes, bool]:
            await second.forget_all()
            return b"old", True

        assert await first.get_or_compute("label", slow) == b"old"
        return await first.get_or_compute("label", Work(b"new"))

    assert with_caches(redis_server, use) == b"new"


def test_a_failed_computation_lets_the_next_caller_try(redis_server: str) -> None:
    async def use(first: Cache, second: Cache) -> bytes:
        started = asyncio.Event()

        async def fail() -> tuple[bytes, bool]:
            started.set()
            await asyncio.sleep(0.05)
            raise ValueError("broken")

        failing = asyncio.create_task(first.get_or_compute("label", fail))
        await started.wait()
        value = await second.get_or_compute("label", Work())
        with pytest.raises(ValueError, match="broken"):
            await failing
        return value

    assert with_caches(redis_server, use) == b"value"


def test_everything_works_without_redis_and_it_is_not_asked_each_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    work = Work()

    async def use() -> None:
        cache = Cache(Settings())
        assert await cache.get_or_compute("label", work) == b"value"
        monkeypatch.setattr(cache._client, "get", None)  # Would fail if it were called.
        assert await cache.get_or_compute("label", work) == b"value"
        assert not await cache.forget_all()
        assert await cache.counts() is None
        await cache.close()

    asyncio.run(use())
    assert work.calls == 2


def test_redis_is_used_again_after_a_pause(
    redis_server: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cache_module, "PAUSE_SECONDS", 0.05)

    async def use(first: Cache, second: Cache) -> CacheCounts | None:
        first._pause(redis.RedisError())
        await first.get_or_compute("label", Work())
        await asyncio.sleep(0.06)
        await first.get_or_compute("label", Work())
        return await first.counts()

    assert with_caches(redis_server, use) == CacheCounts(hits=0, misses=1)


class CountingReranker:
    def __init__(self) -> None:
        self.calls = 0

    def score(self, question: str, passages: list[str]) -> list[float]:
        self.calls += 1
        return [float(-len(passage)) for passage in passages]


class Words:
    def __init__(self, available: bool) -> None:
        self.available = available

    async def search(self, question: str, **_: object) -> list[Any]:
        if not self.available:
            raise WordSearchUnavailableError("off")
        return []


def search_twice(
    url: str, database: str, second_question: str, *, available: bool = True, reindex: bool = False
) -> tuple[SearchOutcome, SearchOutcome, int]:
    reranker = CountingReranker()

    async def use(cache: Cache, _: Cache) -> tuple[SearchOutcome, SearchOutcome, int]:
        engine = create_async_engine(database)
        settings = Settings()
        searcher = CachedSearcher(
            WordEmbedder(), Words(available), reranker, index_version(settings), "test", cache
        )

        async def ask(question: str) -> SearchOutcome:
            async with AsyncSession(engine) as session:
                return await searcher.search(
                    session, question, method=SearchMethod.RERANKED, set_id=FIRST
                )

        first = await ask("Can it cause a rash?")
        if reindex:
            async with AsyncSession(engine) as session, session.begin():
                await session.execute(delete(Chunk))
            await index_labels(engine, WordEmbedder(), settings)
        second = await ask(second_question)
        await engine.dispose()
        return first, second, reranker.calls

    result: tuple[SearchOutcome, SearchOutcome, int] = with_caches(url, use)
    return result


def test_the_same_question_is_searched_once(redis_server: str, indexed_database: str) -> None:
    first, second, searches = search_twice(redis_server, indexed_database, " can it cause  a RASH?")

    assert first.passages
    # Read back from JSON, so this also checks that nothing is lost on the way.
    assert (second, searches) == (first, 1)


def test_labels_prepared_again_are_searched_again(redis_server: str, indexed_database: str) -> None:
    *_, searches = search_twice(
        redis_server, indexed_database, "Can it cause a rash?", reindex=True
    )

    assert searches == 2


def test_results_without_opensearch_are_not_kept(redis_server: str, indexed_database: str) -> None:
    *_, searches = search_twice(
        redis_server, indexed_database, "Can it cause a rash?", available=False
    )

    assert searches == 2


def test_redis_never_sees_the_question(redis_server: str, indexed_database: str) -> None:
    search_twice(redis_server, indexed_database, "Can it cause a rash?")

    async def stored() -> tuple[bytes, list[int]]:
        client: Any = redis.Redis.from_url(redis_server)
        keys = [key async for key in client.scan_iter("rxassist:search:0:*")]
        values = [await client.get(key) for key in keys]
        lifetimes = [await client.ttl(key) for key in keys]
        await client.aclose()
        return b" ".join([*keys, *values]).lower(), lifetimes

    text, lifetimes = asyncio.run(stored())
    assert b"can it cause" not in text
    assert lifetimes
    assert all(0 < seconds <= 3600 for seconds in lifetimes)
