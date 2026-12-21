"""Polite HTTP access to public data services: spaced out, retried and size limited."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable, Mapping

import httpx

MAX_ATTEMPTS = 4
MAX_BACKOFF_SECONDS = 30.0
MAX_RESPONSE_BYTES = 50 * 1024 * 1024
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

logger = logging.getLogger(__name__)


class SourceError(Exception):
    """A public data service could not provide what was asked for."""


class SourceNotFoundError(SourceError):
    """The service answered that the item does not exist."""


class SourceClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        min_interval: float,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._client = client
        self._min_interval = min_interval
        self._sleep = sleep
        self._turn = asyncio.Lock()
        self._next_start = 0.0

    async def get(self, url: str, params: Mapping[str, str] | None = None) -> bytes:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            await self._wait_for_turn()
            retry_after: str | None = None
            try:
                # Without compression, the size limit covers what is held in memory.
                async with self._client.stream(
                    "GET", url, params=params, headers={"Accept-Encoding": "identity"}
                ) as response:
                    if response.status_code == httpx.codes.NOT_FOUND:
                        raise SourceNotFoundError(f"Not found: {url}")
                    if response.is_success:
                        return await _read_limited(response)
                    problem = f"HTTP {response.status_code}"
                    if response.status_code not in RETRYABLE_STATUS:
                        raise SourceError(f"{problem} from {url}")
                    retry_after = response.headers.get("retry-after")
            except httpx.TransportError as error:
                problem = type(error).__name__

            if attempt < MAX_ATTEMPTS:
                delay = _backoff(attempt, retry_after)
                # The rest of the address can name a medication that someone asked about.
                host = httpx.URL(url).host
                logger.warning("%s from %s, retrying in %.1fs", problem, host, delay)
                await self._sleep(delay)
        raise SourceError(f"{problem} from {url} after {MAX_ATTEMPTS} attempts")

    async def _wait_for_turn(self) -> None:
        async with self._turn:
            now = asyncio.get_running_loop().time()
            if (wait := self._next_start - now) > 0:
                await self._sleep(wait)
            self._next_start = max(now, self._next_start) + self._min_interval


async def _read_limited(response: httpx.Response) -> bytes:
    if response.headers.get("content-encoding", "identity") != "identity":
        raise SourceError(f"Unexpected compression from {response.url}")
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) > MAX_RESPONSE_BYTES:
            raise SourceError(f"Response too large from {response.url}")
    return bytes(body)


def _backoff(attempt: int, retry_after: str | None) -> float:
    if retry_after and retry_after.isdigit():
        return min(float(retry_after), MAX_BACKOFF_SECONDS)
    # Random jitter stops many clients from retrying at the same moment.
    ceiling = min(2.0**attempt, MAX_BACKOFF_SECONDS)
    return random.uniform(ceiling / 2, ceiling)  # noqa: S311
