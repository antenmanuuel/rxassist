"""Ask a language model for structured output, within the spending limit.

The rules here are the same for every company: reserve the highest possible cost, send one
request, record the real cost, and pass on only complete output. How to talk to one company is
in claude.py, gpt.py and gemini.py.
"""

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from time import perf_counter
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from rxassist_core.config import Effort, Settings
from rxassist_core.generation.spending import SpendingLedger, price_of

logger = logging.getLogger(__name__)

# Room for the instructions that an API adds to explain the output format.
FORMAT_TOKENS = 1000


class ModelUnavailableError(Exception):
    """The model could not be reached, or no key is set."""


class ModelRefusedError(Exception):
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


class Ending(Enum):
    COMPLETE = "complete"
    REFUSED = "refused"
    # Cut short, for example.
    UNUSABLE = "unusable"


@dataclass(frozen=True)
class Reply:
    text: str
    ending: Ending
    # The company's own word for how it ended.
    outcome: str
    # Not set if the company did not report what it will bill.
    input_tokens: int | None
    # Includes thinking.
    output_tokens: int | None


class Provider(ABC):
    """One company's API. Sends exactly one request, because each reservation stands for one."""

    @abstractmethod
    async def send(
        self,
        *,
        model: str,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        effort: Effort,
        max_tokens: int,
    ) -> Reply: ...

    @abstractmethod
    async def close(self) -> None: ...


def was_never_billed(error: BaseException) -> bool:
    """Whether the request was turned down, or the connection was never made.

    A reply that breaks off began with status 200. A gateway timeout (504) can come after the
    model did its work. Both may be billed.
    """
    cause: BaseException | None = error
    while cause:
        response = getattr(cause, "response", None)
        status = getattr(response, "status_code", None) or getattr(response, "status", None)
        if isinstance(status, int) and status >= 400:
            return status != 504
        # By name, because the SDKs use three different HTTP libraries.
        names = {kind.__name__ for kind in type(cause).__mro__}
        if names & {"ConnectError", "ConnectTimeout", "ClientConnectorError"}:
            return True
        cause = cause.__cause__
    return False


class Writer:
    def __init__(
        self,
        provider: Provider | None,
        engine: AsyncEngine,
        settings: Settings,
        model: str | None = None,
    ) -> None:
        self.model = model or settings.answer_model
        self.price = price_of(self.model)
        self.ledger = SpendingLedger(engine, settings.monthly_spending_limit_usd)
        self._provider = provider
        self._effort = settings.answer_effort
        self._max_tokens = settings.answer_max_tokens

    async def ask[T: BaseModel](
        self, purpose: str, system: str, prompt: str, output: type[T]
    ) -> Completion[T]:
        if self._provider is None:
            raise ModelUnavailableError(f"Set the API key for {self.model} to write answers.")
        # Every object closed and every field required, which all three companies accept.
        schema = anthropic.transform_schema(output)
        # A token is at least one byte, so this can only be too high.
        most_input = len((system + prompt + json.dumps(schema)).encode()) + FORMAT_TOKENS
        highest_cost = self.price.cost(most_input, self._max_tokens)
        call_id = await self.ledger.reserve(purpose, self.model, highest_cost)

        started = perf_counter()
        try:
            reply = await self._provider.send(
                model=self.model,
                system=system,
                prompt=prompt,
                schema=schema,
                effort=self._effort,
                max_tokens=self._max_tokens,
            )
        # Each SDK has its own errors, and their messages can repeat parts of the question. So
        # only the type is kept, whatever it is.
        except Exception as error:
            # In every other case the cost is unknown, and the reservation stays.
            if was_never_billed(error):
                await self._settle(call_id, "rejected", 0, 0, started)
            logger.warning("%s failed: %s", self.model, type(error).__name__)
            raise ModelUnavailableError(type(error).__name__) from None

        if reply.input_tokens is None or reply.output_tokens is None:
            raise UnusableOutputError(reply.outcome)
        cost, duration = await self._settle(
            call_id, reply.outcome, reply.input_tokens, reply.output_tokens, started
        )
        if reply.ending is Ending.REFUSED:
            raise ModelRefusedError
        if reply.ending is not Ending.COMPLETE:
            raise UnusableOutputError(reply.outcome)
        try:
            parsed = output.model_validate_json(reply.text)
        except ValidationError:
            raise UnusableOutputError("The output does not match the schema.") from None
        return Completion(parsed, reply.input_tokens, reply.output_tokens, cost, duration)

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
