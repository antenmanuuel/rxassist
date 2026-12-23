"""What someone asks, and where they are, must not be left behind in any log or store.

Every test sends rare words and numbers through the real application, then looks for them.
"""

import asyncio
import logging
import re
from collections.abc import Collection
from pathlib import Path
from typing import Any

import httpx2
import pytest
import redis.asyncio as redis
from claude_data import fake_client, reply
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langsmith import Client as TracingClient
from langsmith.utils import get_env_var
from search_data import WordEmbedder
from sqlalchemy import MetaData, select
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.core.container import DockerContainer
from testcontainers.core.network import Network
from testcontainers.core.wait_strategies import HttpWaitStrategy, LogMessageWaitStrategy

from rxassist_api.main import create_app
from rxassist_core.config import get_settings
from rxassist_core.generation.writer import Writer
from rxassist_core.retrieval.cached_search import CachedSearcher
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.word_index import Candidate
from rxassist_core.workflow.graph import Workflow

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[3]

# Rare enough that they cannot be in a log or a table by accident.
SECRET = "zyxsecret"  # noqa: S105
QUESTION = f"Can betaine cause a rash with my {SECRET}?"
ZIP_CODE = "98765"
LATITUDE, LONGITUDE = 41.2345678, -87.7654321
PRIVATE = [SECRET, ZIP_CODE, "41.2345", "87.7654"]

REQUESTS: list[tuple[str, dict[str, Any]]] = [
    ("/api/v1/search", {"question": QUESTION}),
    ("/api/v1/answers", {"question": QUESTION}),
    ("/api/v1/assistant", {"question": QUESTION}),
    ("/api/v1/suggestions", {"question": f"I have a headache and {SECRET}"}),
    ("/api/v1/medications/search", {"search": SECRET, "manufacturer": SECRET}),
    ("/api/v1/stores/nearby", {"latitude": LATITUDE, "longitude": LONGITUDE}),
    ("/api/v1/stores/nearby", {"postal_code": ZIP_CODE}),
    ("/api/v1/tools/call", {"name": "find_otc_options", "arguments": {"question": QUESTION}}),
    (
        "/api/v1/tools/call",
        {"name": "find_nearby_stores", "arguments": {"postal_code": ZIP_CODE}},
    ),
    ("/api/v1/tools/call", {"name": SECRET, "arguments": {"question": SECRET}}),
]

ANSWER = {
    "decision": "answer",
    "statements": [
        {"text": "It is rare.", "citations": [{"quote": "A rash is rare.", "source": 1}]}
    ],
    "fully_answered": True,
}


class EqualReranker:
    def score(self, question: str, passages: list[str]) -> list[float]:
        return [1.0 for _ in passages]


class EmptyWordIndex:
    """Available, so that results count as complete and may be cached."""

    async def search(
        self, question: str, *, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]:
        return []


def use_fakes(app: FastAPI, response: httpx2.Response) -> None:
    """Replace the models and Claude, which cost time and money. The rest stays real."""
    searcher = CachedSearcher(
        WordEmbedder(),
        EmptyWordIndex(),
        EqualReranker(),
        index_version(get_settings()),
        "test",
        app.state.cache,
    )
    app.state.searcher = searcher
    writer = Writer(fake_client(lambda _: response), app.state.engine, get_settings())
    app.state.answerer = Workflow(app.state.engine, searcher, writer)


def found_in(text: str) -> list[str]:
    return [value for value in PRIVATE if value in text]


async def read_database(url: str) -> dict[str, str]:
    """Every row of every table, including tables that a later migration adds."""
    engine = create_async_engine(url)
    tables = MetaData()
    async with engine.connect() as connection:
        await connection.run_sync(tables.reflect)
        rows = {
            name: repr((await connection.execute(select(table))).all())
            for name, table in tables.tables.items()
        }
    await engine.dispose()
    return rows


async def read_redis(url: str) -> dict[str, str]:
    client: Any = redis.Redis.from_url(url)
    stored = {}
    async for key in client.scan_iter():
        kind = await client.type(key)
        value = await (client.hgetall(key) if kind == b"hash" else client.get(key))
        stored[key.decode()] = repr(value)
    await client.aclose()
    return stored


@pytest.mark.parametrize(
    "response",
    [reply(ANSWER), httpx2.Response(500, text=f"Could not answer: {QUESTION}")],
    ids=["claude answers", "claude fails"],
)
def test_nothing_private_is_logged_or_stored(
    indexed_database: str,
    redis_server: str,
    response: httpx2.Response,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("RXASSIST_REDIS_URL", redis_server)
    get_settings.cache_clear()
    # More than the application writes by default, which starts at WARNING.
    caplog.set_level(logging.INFO)
    app = create_app()
    with TestClient(app) as client:
        use_fakes(app, response)
        for path, body in REQUESTS:
            status = client.post(path, json=body).status_code
            assert status in (200, 404), (path, status)

    database = asyncio.run(read_database(indexed_database))
    cached = asyncio.run(read_redis(redis_server))
    # Without these, the test would pass because nothing had been written at all.
    assert "answer" in database["model_calls"]
    assert any(re.search(r":[0-9a-f]{64}$", key) for key in cached)

    for name, text in [*database.items(), *cached.items()]:
        assert found_in(name + text) == [], name
    assert found_in(caplog.text) == []
    assert found_in("".join(capfd.readouterr())) == []


def test_failures_do_not_log_what_was_asked(
    caplog: pytest.LogCaptureFixture, capfd: pytest.CaptureFixture[str]
) -> None:
    """The test settings point to a database, OpenSearch and Redis that cannot be reached."""
    caplog.set_level(logging.INFO)
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        for path, body in REQUESTS:
            client.post(path, json=body)
    assert found_in(caplog.text) == []
    assert found_in("".join(capfd.readouterr())) == []


def test_questions_never_reach_a_tracing_service(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """LangGraph sends every input to LangSmith if these variables are set on a computer."""
    sent: list[str] = []

    def record(self: TracingClient, *args: Any, **kwargs: Any) -> None:
        sent.append(repr((args, kwargs)))

    monkeypatch.setattr(TracingClient, "create_run", record)
    monkeypatch.setattr(TracingClient, "update_run", record)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "not-a-real-key")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "http://127.0.0.1:1")
    get_env_var.cache_clear()  # type: ignore[attr-defined]
    try:
        app = create_app()
        with TestClient(app) as client:
            use_fakes(app, reply(ANSWER))
            events = client.post("/api/v1/answers", json={"question": QUESTION}).text
    finally:
        monkeypatch.undo()
        get_env_var.cache_clear()  # type: ignore[attr-defined]
    assert "It is rare." in events
    assert sent == []


def test_the_public_edge_logs_no_visitor() -> None:
    """nginx reports a refused request with the address of the visitor, unless told not to."""
    image = re.search(r"nginx:\S+", (ROOT / "infrastructure/compose.yml").read_text())
    assert image
    ready = LogMessageWaitStrategy("start worker processes")
    web = "server { listen 3000; location / { return 200 ok; } }"
    with (
        Network() as network,
        DockerContainer(image[0])
        .with_network(network)
        .with_network_aliases("web")
        .with_command(
            ["sh", "-c", f"echo '{web}' > /etc/nginx/conf.d/default.conf && nginx -g 'daemon off;'"]
        )
        .waiting_for(ready),
        DockerContainer(image[0])
        .with_network(network)
        .with_volume_mapping(ROOT / "infrastructure/edge.conf", "/etc/nginx/nginx.conf", "ro")
        .with_exposed_ports(8080)
        .waiting_for(HttpWaitStrategy(8080, "/")) as edge,
    ):
        address = f"http://{edge.get_container_host_ip()}:{edge.get_exposed_port(8080)}"
        with httpx2.Client(base_url=address) as client:
            statuses = [
                client.post(
                    f"/api/search?about={SECRET}", headers={"Referer": f"{address}/?q={SECRET}"}
                ).status_code
                for _ in range(25)
            ]
        output = b"".join(edge.get_logs()).decode()
    assert {200, 429} <= set(statuses)
    assert SECRET not in output
    assert "client:" not in output
