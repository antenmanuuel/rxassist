"""GPT, by OpenAI."""

from typing import Any

from openai import AsyncOpenAI
from openai.types.responses import Response

from rxassist_core.config import Effort
from rxassist_core.generation.writer import Ending, Provider, Reply

# OpenAI does not promise a sign of life while the model thinks, so wait longer.
SILENCE_SECONDS = 120


def create_client(key: str) -> AsyncOpenAI:
    # The client would repeat a request that timed out, and both could be billed.
    return AsyncOpenAI(api_key=key, timeout=SILENCE_SECONDS, max_retries=0)


class Gpt(Provider):
    def __init__(self, client: AsyncOpenAI) -> None:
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
        response: Response | None = None
        async with await self._client.responses.create(
            model=model,
            instructions=system,
            input=prompt,
            max_output_tokens=max_tokens,
            reasoning={"effort": effort},
            text={
                "format": {
                    "type": "json_schema",
                    "name": "output",
                    "schema": schema,
                    "strict": True,
                }
            },
            # Questions can be about someone's health, and OpenAI keeps responses otherwise.
            store=False,
            # Without marked places nothing is cached. Writing to the cache costs 25% more than
            # input, which a reservation would not cover.
            prompt_cache_options={"mode": "explicit"},
            stream=True,
        ) as stream:
            async for event in stream:
                if (
                    event.type == "response.completed"
                    or event.type == "response.incomplete"
                    or event.type == "response.failed"
                ):
                    response = event.response
        if response is None:
            raise ConnectionError("The reply broke off.")
        return _read(response)

    async def close(self) -> None:
        await self._client.close()


def _read(response: Response) -> Reply:
    parts = [part for item in response.output if item.type == "message" for part in item.content]
    outcome = str(response.status)
    if response.incomplete_details and response.incomplete_details.reason:
        outcome = response.incomplete_details.reason
    ending = Ending.COMPLETE if outcome == "completed" else Ending.UNUSABLE
    if outcome == "content_filter" or any(part.type == "refusal" for part in parts):
        outcome, ending = "refusal", Ending.REFUSED
    usage = response.usage
    return Reply(
        "".join(part.text for part in parts if part.type == "output_text"),
        ending,
        outcome,
        usage.input_tokens if usage else None,
        usage.output_tokens if usage else None,
    )
