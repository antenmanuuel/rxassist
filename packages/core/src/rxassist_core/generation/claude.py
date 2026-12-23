"""Claude, by Anthropic."""

from typing import Any

from anthropic import AsyncAnthropic

from rxassist_core.config import Effort
from rxassist_core.generation.writer import Ending, Provider, Reply

# Claude sends a sign of life at least every 30 seconds while it thinks.
SILENCE_SECONDS = 60


def create_client(key: str) -> AsyncAnthropic:
    # The client would repeat a request that timed out, and both could be billed.
    return AsyncAnthropic(api_key=key, timeout=SILENCE_SECONDS, max_retries=0)


class Claude(Provider):
    def __init__(self, client: AsyncAnthropic) -> None:
        self._client = client

    async def send(
        self,
        *,
        model: str,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        effort: Effort,
        max_tokens: int,
    ) -> Reply:
        # Streaming keeps the connection alive. The text is not passed on, because nothing may
        # be shown before its citations are checked.
        async with self._client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": schema},
            },
        ) as stream:
            message = await stream.get_final_message()
        endings = {"end_turn": Ending.COMPLETE, "refusal": Ending.REFUSED}
        outcome = message.stop_reason or "unknown"
        return Reply(
            "".join(block.text for block in message.content if block.type == "text"),
            endings.get(outcome, Ending.UNUSABLE),
            outcome,
            message.usage.input_tokens,
            message.usage.output_tokens,
        )

    async def close(self) -> None:
        await self._client.close()
