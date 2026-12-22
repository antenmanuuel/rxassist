"""Keep an agent within our limits: money, calls, and what happens when Claude fails."""

import json
from collections.abc import Awaitable, Callable
from decimal import Decimal
from time import perf_counter
from typing import Any

import anthropic
import httpx2
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.structured_output import StructuredOutputError
from langchain_core.messages import AIMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

from rxassist_core.generation.claude import (
    ClaudeRefusedError,
    ClaudeUnavailableError,
    UnusableOutputError,
)
from rxassist_core.generation.spending import Price, SpendingLedger

# Room for what the API adds to explain tools and the output format.
EXTRA_TOKENS = 3000


class Meter(AgentMiddleware[Any, Any, Any]):
    """Reserves the highest possible cost before each call to Claude. One meter for one run."""

    def __init__(
        self,
        ledger: SpendingLedger,
        *,
        purpose: str,
        model: str,
        price: Price,
        max_tokens: int,
        max_calls: int,
    ) -> None:
        super().__init__()
        self._ledger = ledger
        self._purpose = purpose
        self._model = model
        self._price = price
        self._max_tokens = max_tokens
        self._max_calls = max_calls
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cost = Decimal(0)

    async def awrap_model_call(
        self,
        request: ModelRequest[Any],
        handler: Callable[[ModelRequest[Any]], Awaitable[ModelResponse[Any]]],
    ) -> ModelResponse[Any]:
        if self.calls >= self._max_calls:
            raise UnusableOutputError("Too many steps.")
        self.calls += 1
        if self.calls == self._max_calls:
            # The last call has to answer with what was found so far.
            request = request.override(
                model_settings={**request.model_settings, "tool_choice": {"type": "none"}}
            )
        most_input = _most_tokens(request) + EXTRA_TOKENS
        call_id = await self._ledger.reserve(
            self._purpose, self._model, self._price.cost(most_input, self._max_tokens)
        )
        started = perf_counter()
        unusable = False
        try:
            response = await handler(request)
            message = response.result[0]
        except StructuredOutputError as error:
            # Claude answered, so there is a bill, but not in the requested form.
            message, unusable = error.ai_message, True
        except anthropic.APIError as error:
            if _was_never_billed(error):
                await self._settle(call_id, "rejected", 0, 0, started)
            # Otherwise the cost is unknown, and the reservation stays. The message can
            # repeat parts of the request, so only the type is kept.
            raise ClaudeUnavailableError(type(error).__name__) from None

        usage = message.usage_metadata if isinstance(message, AIMessage) else None
        stop_reason = str(message.response_metadata.get("stop_reason") or "unknown")
        if usage:
            await self._settle(
                call_id, stop_reason, usage["input_tokens"], usage["output_tokens"], started
            )
        if stop_reason == "refusal":
            raise ClaudeRefusedError
        if unusable or stop_reason not in ("end_turn", "tool_use"):
            raise UnusableOutputError(stop_reason)
        return response

    async def _settle(
        self, call_id: int, outcome: str, input_tokens: int, output_tokens: int, started: float
    ) -> None:
        cost = self._price.cost(input_tokens, output_tokens)
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cost += cost
        await self._ledger.settle(
            call_id,
            outcome=outcome,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            duration_ms=round((perf_counter() - started) * 1000),
        )


def _was_never_billed(error: anthropic.APIError) -> bool:
    """Whether Claude refused the request, or the connection was never made.

    An error in the middle of a reply also has a status, but it is the 200 the reply began with.
    """
    if isinstance(error, anthropic.APIStatusError):
        return error.status_code >= 400
    return isinstance(error.__cause__, httpx2.ConnectError | httpx2.ConnectTimeout)


def _most_tokens(request: ModelRequest[Any]) -> int:
    """A token is at least one byte, so this can only be too high."""
    parts = [
        json.dumps(tool if isinstance(tool, dict) else convert_to_openai_tool(tool))
        for tool in request.tools
    ]
    if request.system_message:
        parts.append(str(request.system_message.content))
    for message in request.messages:
        # Tool results carry an artifact that is not sent, so not the whole message.
        parts.append(json.dumps(message.content))
        if isinstance(message, AIMessage):
            parts.append(json.dumps(message.tool_calls))
    return sum(len(part.encode()) for part in parts)
