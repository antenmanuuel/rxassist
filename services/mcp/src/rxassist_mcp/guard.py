"""Limits and error messages that apply to everything an assistant can call."""

import asyncio
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable
from functools import wraps

from sqlalchemy.exc import SQLAlchemyError

from rxassist_core.retrieval.local_model import ModelNotAvailableError
from rxassist_core.retrieval.search import IndexNotReadyError
from rxassist_core.retrieval.word_index import WordSearchUnavailableError
from rxassist_core.sources.http import SourceError
from rxassist_mcp.labels import NotStoredError

TIMEOUT_SECONDS = 30.0
CALLS_PER_MINUTE = 60

logger = logging.getLogger(__name__)


class RateLimiter:
    """Allows a number of calls in any 60 seconds. Stops an assistant that loops."""

    def __init__(self, calls: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._calls = calls
        self._clock = clock
        self._recent: deque[float] = deque()

    def allow(self) -> bool:
        now = self._clock()
        while self._recent and now - self._recent[0] >= 60:
            self._recent.popleft()
        if len(self._recent) >= self._calls:
            return False
        self._recent.append(now)
        return True


class Guard:
    def __init__(self, limiter: RateLimiter, timeout_seconds: float = TIMEOUT_SECONDS) -> None:
        self._limiter = limiter
        self._timeout = timeout_seconds

    def protect[**P, T](
        self, call: Callable[P, Awaitable[T]], failure: type[Exception]
    ) -> Callable[P, Awaitable[T]]:
        """Report expected problems as `failure`, in words that help the assistant go on.

        The log names the kind of problem only. Arguments can be about someone's health.
        """

        @wraps(call)
        async def protected(*args: P.args, **kwargs: P.kwargs) -> T:
            if not self._limiter.allow():
                raise failure("Too many calls. Wait a minute before the next one.")
            try:
                async with asyncio.timeout(self._timeout):
                    return await call(*args, **kwargs)
            except (NotStoredError, IndexNotReadyError, ModelNotAvailableError) as error:
                raise failure(str(error)) from error
            except WordSearchUnavailableError as error:
                raise failure("Search is not available right now.") from error
            except SourceError as error:
                logger.warning("RxNorm lookup failed")
                raise failure("RxNorm is not available right now.") from error
            except TimeoutError as error:
                logger.warning("%s took too long", call.__name__)
                raise failure("This took too long. Try a narrower request.") from error
            except (SQLAlchemyError, OSError) as error:
                logger.warning("%s failed: %s", call.__name__, type(error).__name__)
                raise failure("The label database is not available right now.") from error

        return protected
