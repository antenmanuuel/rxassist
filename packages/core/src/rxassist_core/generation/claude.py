"""Ask Claude for structured output, within the spending limit."""

import json
from dataclasses import dataclass
from decimal import Decimal
from time import perf_counter

import anthropic
import httpx2
from anthropic import AsyncAnthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from rxassist_core.config import Settings
from rxassist_core.generation.spending import PRICES, SpendingLedger

# Claude sends a sign of life at least every 30 seconds while it thinks.
SILENCE_SECONDS = 60
# Room for the instructions that the API adds to explain the output format.
FORMAT_TOKENS = 1000


class ClaudeUnavailableError(Exception):
    """Claude could not be reached, or no key is set."""


class ClaudeRefusedError(Exception):
    """A safety check stopped the response."""


class UnusableOutputError(Exception):
    """The response was cut short or did not have the requested structure."""


@dataclass(frozen=True)
class Completion[T: BaseModel]:
    output: T
    input_tokens: int
    output_tokens: int
    cost: Decimal
    duration_ms: int


def create_client(settings: Settings) -> AsyncAnthropic | None:
    key = settings.anthropic_api_key
    if not key:
        return None
    # The client would repeat a request that timed out, and both could be billed. Each
    # reservation has to stand for one request.
    return AsyncAnthropic(api_key=key.get_secret_value(), timeout=SILENCE_SECONDS, max_retries=0)


def _was_never_billed(error: anthropic.APIError) -> bool:
    """Whether Claude refused the request, or the connection was never made."""
    return isinstance(error, anthropic.APIStatusError) or isinstance(
        error.__cause__, httpx2.ConnectError | httpx2.ConnectTimeout
    )


class Claude:
    def __init__(
        self,
        client: AsyncAnthropic | None,
        engine: AsyncEngine,
        settings: Settings,
        model: str | None = None,
    ) -> None:
        self.model = model or settings.answer_model
        self.price = PRICES[self.model]  # A model without a known price must not run.
        self.ledger = SpendingLedger(engine, settings.monthly_spending_limit_usd)
        self._client = client
        self._effort = settings.answer_effort
        self._max_tokens = settings.answer_max_tokens

    async def ask[T: BaseModel](
        self, purpose: str, system: str, prompt: str, output: type[T]
    ) -> Completion[T]:
        if self._client is None:
            raise ClaudeUnavailableError("Set RXASSIST_ANTHROPIC_API_KEY to write answers.")
        schema = anthropic.transform_schema(output)
        # A token is at least one byte, so this can only be too high.
        most_input = len((system + prompt + json.dumps(schema)).encode()) + FORMAT_TOKENS
        highest_cost = self.price.cost(most_input, self._max_tokens)
        call_id = await self.ledger.reserve(purpose, self.model, highest_cost)

        started = perf_counter()
        opened = False
        try:
            # Streaming keeps the connection alive. The text is not passed on, because
            # nothing may be shown before its citations are checked.
            async with self._client.messages.stream(
                model=self.model,
                max_tokens=self._max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": self._effort,
                    "format": {"type": "json_schema", "schema": schema},
                },
            ) as stream:
                opened = True
                message = await stream.get_final_message()
        except anthropic.APIError as error:
            # In every other case the cost is unknown, and the reservation stays.
            if not opened and _was_never_billed(error):
                await self._settle(call_id, "rejected", 0, 0, started)
            # The message can repeat parts of the request, so only the type is kept.
            raise ClaudeUnavailableError(type(error).__name__) from None

        usage = message.usage
        stop_reason = message.stop_reason or "unknown"
        cost, duration = await self._settle(
            call_id, stop_reason, usage.input_tokens, usage.output_tokens, started
        )
        if stop_reason == "refusal":
            raise ClaudeRefusedError
        if stop_reason != "end_turn":
            raise UnusableOutputError(stop_reason)
        text = "".join(block.text for block in message.content if block.type == "text")
        try:
            parsed = output.model_validate_json(text)
        except ValidationError:
            raise UnusableOutputError("The output does not match the schema.") from None
        return Completion(parsed, usage.input_tokens, usage.output_tokens, cost, duration)

    async def _settle(
        self, call_id: int, outcome: str, input_tokens: int, output_tokens: int, started: float
    ) -> tuple[Decimal, int]:
        cost = self.price.cost(input_tokens, output_tokens)
        duration = round((perf_counter() - started) * 1000)
        await self.ledger.settle(
            call_id,
            outcome=outcome,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            duration_ms=duration,
        )
        return cost, duration
