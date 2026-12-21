"""Connect a real MCP client to the server, without a model or outside services."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
from mcp import Client
from mcp.types import TextContent
from search_data import WordEmbedder

from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.search import Searcher
from rxassist_core.retrieval.word_index import OpenSearchIndex
from rxassist_core.sources.http import SourceClient
from rxassist_core.sources.rxnorm import RxNorm
from rxassist_mcp.context import App
from rxassist_mcp.guard import Guard
from rxassist_mcp.server import create_server


class LengthReranker:
    def score(self, question: str, passages: list[str]) -> list[float]:
        return [float(-len(passage)) for passage in passages]


def rxnorm_response(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/related.json"):
        # Codes that search_data.py gives its medications: one stored, one not.
        concepts = [{"rxcui": "12", "name": "alphaine", "tty": "IN"}]
        concepts.append({"rxcui": "999", "name": "other", "tty": "IN"})
        group = {"conceptGroup": [{"conceptProperties": concepts}]}
        return httpx.Response(200, json={"relatedGroup": group})
    return httpx.Response(200, json={"idGroup": {"rxnormId": ["5"]}})


def make_searcher() -> tuple[Searcher, OpenSearchIndex]:
    settings = get_settings()
    words = OpenSearchIndex(settings)
    return Searcher(WordEmbedder(), words, LengthReranker(), index_version(settings)), words


@asynccontextmanager
async def open_test_app() -> AsyncIterator[App]:
    engine = create_engine(get_settings(), read_only=True)
    searcher, words = make_searcher()
    transport = httpx.MockTransport(rxnorm_response)
    async with httpx.AsyncClient(transport=transport) as client:
        yield App(engine, searcher, RxNorm(SourceClient(client, min_interval=0)))
    await words.close()
    await engine.dispose()


def use[T](action: Callable[[Client], Awaitable[T]], guard: Guard | None = None) -> T:
    async def connect() -> T:
        async with Client(create_server(open_test_app, guard)) as client:
            return await action(client)

    return asyncio.run(connect())


def call(name: str, /, **arguments: Any) -> dict[str, Any]:
    result = use(lambda client: client.call_tool(name, arguments))
    assert not result.is_error, result.content
    assert result.structured_content is not None
    content: dict[str, Any] = result.structured_content
    return content


def failure(name: str, guard: Guard | None = None, /, **arguments: Any) -> str:
    result = use(lambda client: client.call_tool(name, arguments), guard)
    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    return result.content[0].text
