"""Keep an agent within our limits: money, calls, and what happens when the model fails."""

import json
import logging
from collections.abc import Awaitable, Callable
from decimal import Decimal
from time import perf_counter
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.structured_output import StructuredOutputError
from langchain_core.messages import AIMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

from rxassist_core.generation.spending import Price, SpendingLedger
from rxassist_core.generation.writer import (
    ModelRefusedError,
    ModelUnavailableError,
    UnusableOutputError,
    was_never_billed,
)

logger = logging.getLogger(__name__)

# Room for what the API adds to explain tools and the output format.
EXTRA_TOKENS = 3000


class Meter(AgentMiddleware[Any, Any, Any]):
    """Reserves the highest possible cost before each call to the model. One meter for one run."""

    def __init__(
        self,
        ledger: SpendingLedger,
        *,
        purpose: str,
        model: str,
        price: Price,
        max_tokens: int,
        max_calls: int,
        no_more_tools: Any,
    ) -> None:
        super().__init__()
        self._ledger = ledger
        self._purpose = purpose
        self._model = model
        self._price = price
        self._max_tokens = max_tokens
        self._max_calls = max_calls
        self._no_more_tools = no_more_tools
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
                model_settings={**request.model_settings, "tool_choice": self._no_more_tools}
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
            # The model answered, so there is a bill, but not in the requested form.
            message, unusable = error.ai_message, True
        # Each company has its own errors, and their messages can repeat parts of the question. So
        # only the type is kept, whatever it is.
        except Exception as error:
            # In every other case the cost is unknown, and the reservation stays.
            if was_never_billed(error):
                await self._settle(call_id, "rejected", 0, 0, started)
            logger.warning("%s failed: %s", self._model, type(error).__name__)
            raise ModelUnavailableError(type(error).__name__) from None

        usage = message.usage_metadata if isinstance(message, AIMessage) else None
        # LangChain translates each company's words for how a reply ended.
        ending = str(message.response_metadata.get("normalized_finish_reason") or "unknown")
        if usage:
            await self._settle(
                call_id, ending, usage["input_tokens"], usage["output_tokens"], started
            )
        if ending in ("refusal", "content_filter"):
            raise ModelRefusedError
        if unusable or ending not in ("stop", "tool_call"):
            raise UnusableOutputError(ending)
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


def _most_tokens(request: ModelRequest[Any]) -> int:
    """A token is at least one byte, so this can only be too high."""
    parts = [
        json.dumps(tool if isinstance(tool, dict) else convert_to_openai_tool(tool))
        for tool in request.tools
    ]
    if request.system_message:
        parts.append(str(request.system_message.content))
    thoughts = 0
    for message in request.messages:
        # Tool results carry an artifact that is not sent, so not the whole message.
        parts.append(json.dumps(message.content))
        if isinstance(message, AIMessage):
            parts.append(json.dumps(message.tool_calls))
            # Its earlier thoughts can be sent back in a form that does not show their length.
            thoughts += message.usage_metadata["output_tokens"] if message.usage_metadata else 0
    return sum(len(part.encode()) for part in parts) + thoughts
