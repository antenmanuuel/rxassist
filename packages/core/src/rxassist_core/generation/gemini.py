"""Gemini, by Google."""

from typing import Any

import httpx2
from google.genai import Client
from google.genai.types import (
    FinishReason,
    GenerateContentConfig,
    GenerateContentResponseUsageMetadata,
    HttpOptions,
    HttpRetryOptions,
    ThinkingConfig,
    ThinkingLevel,
)

from rxassist_core.config import Effort
from rxassist_core.generation.writer import Ending, Provider, Reply

# Google does not promise a sign of life while the model thinks, so wait longer.
SILENCE_SECONDS = 120

REFUSED = {
    FinishReason.SAFETY,
    FinishReason.PROHIBITED_CONTENT,
    FinishReason.BLOCKLIST,
    FinishReason.RECITATION,
    FinishReason.SPII,
}


def create_client(key: str, transport: httpx2.AsyncBaseTransport | None = None) -> Client:
    return Client(
        api_key=key,
        # Never Google Cloud, whatever is set on this computer.
        vertexai=False,
        http_options=HttpOptions(
            timeout=SILENCE_SECONDS * 1000,
            # One attempt, so no retries. Without this line the SDK can still send a request
            # again, and both could be billed.
            retry_options=HttpRetryOptions(attempts=1),
            httpx_async_client=httpx2.AsyncClient(transport=transport),
        ),
    )


class Gemini(Provider):
    def __init__(self, client: Client) -> None:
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
        text = ""
        reason: FinishReason | None = None
        blocked = False
        usage: GenerateContentResponseUsageMetadata | None = None
        async for chunk in await self._client.aio.models.generate_content_stream(
            model=model,
            contents=prompt,
            config=GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=max_tokens,
                thinking_config=ThinkingConfig(thinking_level=ThinkingLevel(effort.upper())),
                response_mime_type="application/json",
                response_json_schema=schema,
            ),
        ):
            # Each count is a total so far, so the last one is the bill.
            usage = chunk.usage_metadata or usage
            blocked |= bool(chunk.prompt_feedback and chunk.prompt_feedback.block_reason)
            for candidate in chunk.candidates or []:
                reason = candidate.finish_reason or reason
                parts = candidate.content.parts if candidate.content else None
                text += "".join(part.text or "" for part in parts or [] if not part.thought)
        if reason is None and not blocked:
            raise ConnectionError("The reply broke off.")
        ending = Ending.COMPLETE if reason is FinishReason.STOP else Ending.UNUSABLE
        if blocked or reason in REFUSED:
            ending = Ending.REFUSED
        return Reply(
            text,
            ending,
            reason.value if reason else "blocked",
            usage.prompt_token_count or 0 if usage else None,
            (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
            if usage
            else None,
        )

    async def close(self) -> None:
        await self._client.aio.aclose()
        self._client.close()
