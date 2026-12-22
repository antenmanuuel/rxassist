"""A shared, short-lived cache in Redis. Everything works without it, only slower."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import LockError, RedisError

from rxassist_core.config import Settings

# Redis answers in about a millisecond. Waiting longer would cost more than the cache saves.
TIMEOUT_SECONDS = 0.25
# After a failure, how long to work without Redis before trying it again.
PAUSE_SECONDS = 5
# A process that stops while computing must not block the others for longer than this.
LOCK_SECONDS = 2
POLL_SECONDS = 0.02

PREFIX = "rxassist:search"
GENERATION = f"{PREFIX}:generation"
COUNTS = f"{PREFIX}:counts"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CacheCounts:
    """Since Redis started. Every copy of the API adds to the same numbers."""

    hits: int
    misses: int


class Cache:
    def __init__(self, settings: Settings) -> None:
        self._seconds = settings.search_cache_seconds
        self._paused_until = 0.0
        # Typed loosely, because the library cannot say whether it returns bytes or text.
        self._client: Any = redis.Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_timeout=TIMEOUT_SECONDS,
            socket_connect_timeout=TIMEOUT_SECONDS,
            # A failed call goes straight to the slow path instead of being tried again.
            retry=Retry(NoBackoff(), 0),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_or_compute(
        self, name: str, compute: Callable[[], Awaitable[tuple[bytes, bool]]]
    ) -> bytes:
        """Return the stored value, or compute it once however many callers ask for it.

        `compute` also says whether its value may be stored.
        """
        if self._is_paused():
            return (await compute())[0]
        try:
            # Part of the key, so a value that was computed from old labels is never found again.
            generation = int(await self._client.get(GENERATION) or 0)
            key = f"{PREFIX}:{generation}:{name}"
            lock = self._client.lock(f"{key}:lock", timeout=LOCK_SECONDS, blocking=False)
            stored = await self._client.get(key)
            has_lock = stored is None and await lock.acquire()
            if stored is None and not has_lock:
                stored = await self._wait_for(key)
            await self._count("misses" if stored is None else "hits")
        except RedisError as error:
            self._pause(error)
            return (await compute())[0]
        if stored is not None:
            found: bytes = stored
            return found

        try:
            value, may_store = await compute()
            if may_store:
                await self._try(self._client.set(key, value, ex=self._seconds))
            return value
        finally:
            if has_lock:
                # The lock may have expired, and then someone else has it.
                with suppress(LockError):
                    await self._try(lock.release())

    async def _wait_for(self, key: str) -> bytes | None:
        """Wait for the caller that is computing this. None if it stopped without a value."""
        deadline = time.monotonic() + LOCK_SECONDS
        while time.monotonic() < deadline:
            await asyncio.sleep(POLL_SECONDS)
            stored, locked = await self._client.mget(key, f"{key}:lock")
            if stored is not None or locked is None:
                found: bytes | None = stored
                return found
        return None

    async def forget_all(self) -> bool:
        """Stop using every stored value. False if Redis could not be told."""
        try:
            await self._client.incr(GENERATION)
        except RedisError as error:
            logger.warning("The cache was not cleared: %s", type(error).__name__)
            return False
        return True

    async def counts(self) -> CacheCounts | None:
        """None if Redis cannot be used."""
        try:
            hits, misses = await self._client.hmget(COUNTS, ["hits", "misses"])
        except RedisError:
            return None
        return CacheCounts(int(hits or 0), int(misses or 0))

    async def _count(self, name: str) -> None:
        await self._client.hincrby(COUNTS, name, 1)

    async def _try(self, call: Awaitable[object]) -> None:
        try:
            await call
        except LockError:
            raise
        except RedisError as error:
            self._pause(error)

    def _is_paused(self) -> bool:
        return time.monotonic() < self._paused_until

    def _pause(self, error: RedisError) -> None:
        # The error can repeat the address and password, so only its type is kept.
        logger.warning("Working without the cache: %s", type(error).__name__)
        self._paused_until = time.monotonic() + PAUSE_SECONDS
