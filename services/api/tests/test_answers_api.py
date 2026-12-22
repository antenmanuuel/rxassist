import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from claude_data import fake_client, reply
from fastapi.testclient import TestClient
from search_data import WordEmbedder, add_indexed_labels
from sqlalchemy.ext.asyncio import create_async_engine

from rxassist_api.main import create_app
from rxassist_core.config import Settings, get_settings
from rxassist_core.generation.claude import Claude
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.search import Searcher
from rxassist_core.workflow.graph import Workflow

pytestmark = pytest.mark.integration

RARE = {"text": "It is rare.", "citations": [{"quote": "A rash is rare.", "source": 1}]}
INVENTED = {"text": "It is safe.", "citations": [{"quote": "Always safe to use", "source": 1}]}


class EqualReranker:
    def score(self, question: str, passages: list[str]) -> list[float]:
        return [1.0 for _ in passages]


def ask(
    database: str,
    question: object,
    handle: Callable[[httpx2.Request], httpx2.Response] | None,
    settings: Settings | None = None,
    indexed: bool = True,
) -> tuple[int, list[dict[str, Any]]]:
    async def prepare() -> None:
        engine = create_async_engine(database)
        await add_indexed_labels(engine)
        await engine.dispose()

    if indexed:
        asyncio.run(prepare())
    app = create_app()
    with TestClient(app) as client:
        searcher = Searcher(
            WordEmbedder(), app.state.word_index, EqualReranker(), index_version(get_settings())
        )
        claude = Claude(
            fake_client(handle) if handle else None, app.state.engine, settings or get_settings()
        )
        app.state.answerer = Workflow(app.state.engine, searcher, claude)
        response = client.post("/api/v1/answers", json={"question": question})
    lines = response.text.splitlines()
    events = [json.loads(line[6:]) for line in lines if line.startswith("data: ")]
    return response.status_code, events


def test_progress_comes_first_and_only_checked_statements_are_sent(database: str) -> None:
    draft = {"decision": "answer", "statements": [RARE, INVENTED], "fully_answered": True}
    _, events = ask(database, "Can betaine cause a rash?", lambda _: reply(draft))

    assert [event.get("stage") for event in events] == ["searching", "writing", "checking", None]
    answer = events[-1]
    assert (answer["type"], answer["decision"], answer["removed"]) == ("answer", "answer", 1)
    assert answer["statements"] == [
        {
            "text": "It is rare.",
            "ingredients": [],
            "brand": None,
            "citations": [
                {"source": 1, "quote": "A rash is rare.", "start_offset": 0, "end_offset": 15}
            ],
        }
    ]
    [source] = answer["sources"]
    assert (source["number"], source["label_title"], source["section_position"]) == (1, "Beta", 1)
    # Word search has no server in this test.
    assert answer["complete"] is False
    assert "Always safe" not in json.dumps(events)


def test_failures_have_a_reason_that_repeats_nothing_private(database: str) -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(500, text="private rash")

    _, events = ask(database, "private rash", fail)
    assert events[-1] == {"type": "failed", "reason": "claude_unavailable"}


@pytest.mark.parametrize(
    ("response", "reason"),
    [(reply("", "refusal"), "refused"), (reply("{", "max_tokens"), "unusable")],
)
def test_unusable_responses_become_failures(
    database: str, response: httpx2.Response, reason: str
) -> None:
    _, events = ask(database, "rash", lambda _: response)
    assert events[-1] == {"type": "failed", "reason": reason}


def test_a_missing_key_and_a_used_up_budget_are_different(database: str) -> None:
    _, without_key = ask(database, "rash", None)
    assert without_key[-1]["reason"] == "claude_unavailable"

    no_budget = get_settings().model_copy(update={"monthly_spending_limit_usd": 0})
    _, used_up = ask(database, "rash", lambda _: reply({}), no_budget, indexed=False)
    assert used_up[-1]["reason"] == "spending_limit"


def test_a_missing_index_is_reported(database: str) -> None:
    _, events = ask(database, "rash", None, indexed=False)
    assert events[-1] == {"type": "failed", "reason": "search_unavailable"}


def test_unusable_questions_are_refused(database: str) -> None:
    status, _ = ask(database, "  ", None, indexed=False)
    assert status == 422
