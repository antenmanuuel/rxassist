"""The same rules for every company, through its real SDK and a network that is not there."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from claude_data import fake_client, reply
from company_data import fake_gemini, fake_gpt, gemini_reply, gpt_reply, stream
from pydantic import BaseModel, SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from rxassist_core.config import Settings
from rxassist_core.generation import claude, gpt
from rxassist_core.generation.providers import company_of, create_provider
from rxassist_core.generation.spending import PRICES, SpendingLimitError
from rxassist_core.generation.writer import (
    ModelRefusedError,
    ModelUnavailableError,
    Provider,
    UnusableOutputError,
    Writer,
)
from rxassist_core.models import ModelCall

pytestmark = pytest.mark.integration

type Handle = Callable[[httpx2.Request], httpx2.Response]


@dataclass(frozen=True)
class Fake:
    """One company."""

    model: str
    connect: Callable[[Handle], Provider]
    reply: Callable[..., httpx2.Response]
    # Its words for a complete, a refused and a cut reply.
    complete: str
    refused: str
    cut: str

    def cost(self) -> Decimal:
        """Of 1,000 tokens in and 100 out, thinking included."""
        return PRICES[self.model].cost(1000, 100)


CLAUDE = Fake("claude-opus-5-6", fake_client, reply, "end_turn", "refusal", "max_tokens")
GPT = Fake("gpt-6.2-sol", fake_gpt, gpt_reply, "completed", "refusal", "max_output_tokens")
GEMINI = Fake("gemini-3.8-flash", fake_gemini, gemini_reply, "STOP", "SAFETY", "MAX_TOKENS")

every_company = pytest.mark.parametrize("fake", [CLAUDE, GPT, GEMINI], ids=lambda fake: fake.model)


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


def writer(fake: Fake, engine: AsyncEngine, handle: Handle, limit: str = "5") -> Writer:
    settings = Settings(monthly_spending_limit_usd=Decimal(limit))
    return Writer(fake.connect(handle), engine, settings, fake.model)


@every_company
def test_a_call_returns_the_output_and_records_its_real_cost(database: str, fake: Fake) -> None:
    async def work(engine: AsyncEngine) -> None:
        asked = await writer(fake, engine, lambda _: fake.reply({"word": "dry"})).ask(
            "test", "s", "p", Word
        )
        assert asked.output == Word(word="dry")
        assert asked.cost == fake.cost()
        [call] = await calls(engine)
        assert (call.model, call.outcome) == (fake.model, fake.complete)
        assert call.cost_usd == fake.cost()
        assert (call.input_tokens, call.output_tokens) == (1000, 100)

    run(database, work)


def test_the_price_is_for_a_million_tokens(database: str) -> None:
    assert CLAUDE.cost() == Decimal("0.006")  # 1,000 tokens at $4 and 100 tokens at $20.


@every_company
@pytest.mark.parametrize("problem", ["refused", "cut", "other structure"])
def test_unusable_responses_are_refused_but_still_paid_for(
    database: str, fake: Fake, problem: str
) -> None:
    response = {
        "refused": fake.reply("", fake.refused),
        "cut": fake.reply('{"wo', fake.cut),
        "other structure": fake.reply({"other": 1}),
    }[problem]

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelRefusedError if problem == "refused" else UnusableOutputError):
            await writer(fake, engine, lambda _: response).ask("test", "s", "p", Word)
        [call] = await calls(engine)
        assert call.cost_usd == fake.cost()

    run(database, work)


def test_a_question_that_google_blocks_is_a_refusal(database: str) -> None:
    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelRefusedError):
            await writer(GEMINI, engine, lambda _: gemini_reply("", "blocked")).ask(
                "test", "s", "p", Word
            )

    run(database, work)


@every_company
@pytest.mark.parametrize("status", [400, 429, 503])
def test_a_rejected_request_costs_nothing_and_is_neither_repeated_nor_quoted(
    database: str, fake: Fake, status: int, caplog: pytest.LogCaptureFixture
) -> None:
    requests = 0

    def reject(_: httpx2.Request) -> httpx2.Response:
        nonlocal requests
        requests += 1
        error = {"type": "invalid", "code": status, "status": "BAD", "message": "private rash"}
        return httpx2.Response(status, json={"type": "error", "error": error})

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelUnavailableError) as error:
            await writer(fake, engine, reject).ask("test", "s", "private rash", Word)
        assert "private" not in str(error.value) + caplog.text
        assert requests == 1
        [call] = await calls(engine)
        assert (call.outcome, call.cost_usd) == ("rejected", Decimal(0))

    run(database, work)


@every_company
@pytest.mark.parametrize(
    ("failure", "sent"),
    [(httpx2.ReadTimeout, True), (httpx2.ReadError, True), (httpx2.ConnectError, False)],
)
def test_a_lost_request_keeps_its_highest_cost_unless_it_was_never_sent(
    database: str, fake: Fake, failure: type[httpx2.TransportError], sent: bool
) -> None:
    requests = 0

    def fail(_: httpx2.Request) -> httpx2.Response:
        nonlocal requests
        requests += 1
        raise failure("lost")

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelUnavailableError):
            await writer(fake, engine, fail).ask("test", "s", "p", Word)
        assert requests == 1
        [call] = await calls(engine)
        assert call.outcome == ("started" if sent else "rejected")
        # 8,000 is the most output that one answer can have.
        assert (call.cost_usd > PRICES[fake.model].cost(0, 8000)) == sent

    run(database, work)


@pytest.mark.parametrize("fake", [GPT, GEMINI], ids=lambda fake: fake.model)
def test_a_reply_that_breaks_off_keeps_its_highest_cost(database: str, fake: Fake) -> None:
    beginning: dict[str, Any] = (
        {"type": "response.output_text.delta", "delta": "{", "sequence_number": 0}
        if fake is GPT
        else {"candidates": [{"content": {"role": "model", "parts": [{"text": "{"}]}}]}
    )

    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelUnavailableError):
            await writer(fake, engine, lambda _: stream(beginning)).ask("test", "s", "p", Word)
        [call] = await calls(engine)
        assert call.outcome == "started"

    run(database, work)


@every_company
def test_what_is_sent(database: str, fake: Fake) -> None:
    sent: list[dict[str, Any]] = []

    def keep(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return fake.reply({"word": "dry"})

    async def work(engine: AsyncEngine) -> None:
        await writer(fake, engine, keep).ask("test", "Be brief.", "Which word?", Word)

    run(database, work)
    [body] = sent
    if fake is GPT:
        assert body["store"] is False
        # Otherwise OpenAI bills 25% more for input than was reserved.
        assert body["prompt_cache_options"] == {"mode": "explicit"}
        assert body["max_output_tokens"] == 8000
        assert body["text"]["format"]["schema"]["additionalProperties"] is False
    elif fake is GEMINI:
        options = body["generationConfig"]
        assert options["maxOutputTokens"] == 8000
        assert options["thinkingConfig"] == {"thinking_level": "LOW"}
        assert options["responseJsonSchema"]["required"] == ["word"]
    else:
        assert body["max_tokens"] == 8000
        assert body["output_config"]["effort"] == "low"


def test_calls_at_the_same_time_cannot_pass_the_limit_together(database: str) -> None:
    requests = 0

    def count(_: httpx2.Request) -> httpx2.Response:
        nonlocal requests
        requests += 1
        return reply({"word": "dry"}, output_tokens=8000)

    async def work(engine: AsyncEngine) -> None:
        model = writer(CLAUDE, engine, count, limit="0.40")  # Room for two calls of about $0.17.
        results = await asyncio.gather(
            *(model.ask("test", "s", "p", Word) for _ in range(6)), return_exceptions=True
        )
        assert sum(isinstance(result, SpendingLimitError) for result in results) == 4
        assert requests == 2
        assert await model.ledger.spent_this_month() <= Decimal("0.40")

    run(database, work)


def test_without_a_key_nothing_is_sent_or_recorded(database: str) -> None:
    async def work(engine: AsyncEngine) -> None:
        with pytest.raises(ModelUnavailableError, match="API key"):
            await Writer(None, engine, Settings()).ask("test", "s", "p", Word)
        assert await calls(engine) == []

    run(database, work)


@pytest.mark.parametrize(
    ("keys", "model", "expected"),
    [
        ([], "", "claude-sonnet-5-6"),
        (["anthropic", "openai", "google"], "", "claude-sonnet-5-6"),
        (["openai", "google"], "", "gpt-6.2-sol"),
        (["google"], "", "gemini-3.8-flash"),
        (["anthropic", "google"], "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"),
    ],
)
def test_the_key_chooses_the_model_unless_one_is_named(
    keys: list[str], model: str, expected: str
) -> None:
    values: dict[str, Any] = {f"{name}_api_key": SecretStr("not-a-real-key") for name in keys}
    settings = Settings(answer_model=model, **values)

    assert settings.answer_model == expected
    provider = create_provider(settings)
    assert (provider is None) == (not keys)
    if provider:
        assert type(provider).__name__ == company_of(expected).assistant.title()


def test_the_key_of_another_company_is_not_used() -> None:
    settings = Settings(answer_model="gpt-6-luna", anthropic_api_key=SecretStr("not-a-real-key"))

    assert create_provider(settings) is None


def test_every_priced_model_belongs_to_a_company_and_others_do_not_run() -> None:
    assert {company_of(model).name for model in PRICES} == {"Anthropic", "OpenAI", "Google"}
    with pytest.raises(ValueError, match="can be claude-opus-5-6"):
        Writer(None, create_async_engine("postgresql+asyncpg://"), Settings(answer_model="gpt-1"))


def test_no_client_repeats_requests_by_itself() -> None:
    key = "not-a-real-key"
    assert claude.create_client(key).max_retries == 0
    assert gpt.create_client(key).max_retries == 0
