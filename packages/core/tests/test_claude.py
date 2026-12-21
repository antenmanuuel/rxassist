import asyncio
from collections.abc import Awaitable, Callable
from decimal import Decimal

import httpx2
import pytest
from claude_data import fake_client, reply
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from rxassist_core.config import Settings
from rxassist_core.generation.claude import (
    Claude,
    ClaudeRefusedError,
    ClaudeUnavailableError,
    UnusableOutputError,
    create_client,
)
from rxassist_core.generation.spending import SpendingLimitError
from rxassist_core.models import ModelCall

pytestmark = pytest.mark.integration


class Word(BaseModel):
    word: str


def run(database: str, work: Callable[[AsyncEngine], Awaitable[None]]) -> None:
    async def go() -> None:
        engine = create_async_engine(database)
        try:
            await work(engine)
        finally:
            await engine.dispose()

    asyncio.run(go())


async def calls(engine: AsyncEngine) -> list[ModelCall]:
    async with AsyncSession(engine) as session:
        return list(await session.scalars(select(ModelCall).order_by(ModelCall.id)))


def claude(
    engine: AsyncEngine, handle: Callable[[httpx2.Request], httpx2.Response], limit: str = "5"
) -> Claude:
    settings = Settings(monthly_spending_limit_usd=Decimal(limit))
    return Claude(fake_client(handle), engine, settings, "claude-opus-5-6")


def test_a_call_returns_the_output_and_records_its_real_cost(database: str) -> None:
    async def work(engine: AsyncEngine) -> None:
        asked = await claude(engine, lambda _: reply({"word": "dry"})).ask("test", "s", "p", Word)
        assert asked.output == Word(word="dry")
        # 1,000 tokens at $4 and 100 tokens at $20 for a million.
        assert asked.cost == Decimal("0.006")
        [call] = await calls(engine)
        assert (call.outcome, call.cost_usd) == ("end_turn", Decimal("0.006"))
        assert (call.input_tokens, call.output_tokens) == (1000, 100)

    run(database, work)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (reply("", "refusal"), ClaudeRefusedError),
        (reply('{"wo', "max_tokens"), UnusableOutputError),
        (reply("", "schema_enforcement_failed"), UnusableOutputError),
        (reply({"other": 1}), UnusableOutputError),
    ],
)
def test_unusable_responses_are_refused_but_still_paid_for(
    database: str, response: httpx2.Response, error: type[Exception]
) -> None:
    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(error):
            await claude(engine, lambda _: response).ask("test", "s", "p", Word)
        [call] = await calls(engine)
        assert call.cost_usd == Decimal("0.006")

    run(database, work)


def test_a_rejected_request_costs_nothing_and_does_not_repeat_the_prompt(database: str) -> None:
    def reject(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            400, json={"type": "error", "error": {"type": "invalid", "message": "private rash"}}
        )

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ClaudeUnavailableError) as error:
            await claude(engine, reject).ask("test", "s", "private rash", Word)
        assert "private" not in str(error.value)
        [call] = await calls(engine)
        assert (call.outcome, call.cost_usd) == ("rejected", Decimal(0))

    run(database, work)


@pytest.mark.parametrize(
    ("failure", "sent"),
    [(httpx2.ReadTimeout, True), (httpx2.ReadError, True), (httpx2.ConnectError, False)],
)
def test_a_lost_request_keeps_its_highest_cost_unless_it_was_never_sent(
    database: str, failure: type[httpx2.TransportError], sent: bool
) -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        raise failure("lost")

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ClaudeUnavailableError):
            await claude(engine, fail).ask("test", "s", "p", Word)
        [call] = await calls(engine)
        assert call.outcome == ("started" if sent else "rejected")
        # 8,000 output tokens alone cost $0.16.
        assert (call.cost_usd > Decimal("0.16")) == sent

    run(database, work)


def test_calls_at_the_same_time_cannot_pass_the_limit_together(database: str) -> None:
    requests = 0

    def count(_: httpx2.Request) -> httpx2.Response:
        nonlocal requests
        requests += 1
        return reply({"word": "dry"}, output_tokens=8000)

    async def work(engine: AsyncEngine) -> None:
        model = claude(engine, count, limit="0.40")  # Room for two calls of about $0.17.
        results = await asyncio.gather(
            *(model.ask("test", "s", "p", Word) for _ in range(6)), return_exceptions=True
        )
        assert sum(isinstance(result, SpendingLimitError) for result in results) == 4
        assert requests == 2
        assert await model.ledger.spent_this_month() <= Decimal("0.40")

    run(database, work)


def test_without_a_key_nothing_is_sent_or_recorded(database: str) -> None:
    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ClaudeUnavailableError, match="API_KEY"):
            await Claude(None, engine, Settings()).ask("test", "s", "p", Word)
        assert await calls(engine) == []

    run(database, work)


def test_the_client_does_not_repeat_requests_by_itself() -> None:
    client = create_client(Settings(anthropic_api_key=SecretStr("not-a-real-key")))
    assert client is not None
    assert client.max_retries == 0
