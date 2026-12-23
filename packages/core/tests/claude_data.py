"""A Claude server that never leaves the test process."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
from anthropic import AsyncAnthropic

from rxassist_core.generation.claude import Claude


def reply(
    output: object,
    stop_reason: str = "end_turn",
    input_tokens: int = 1000,
    output_tokens: int = 100,
) -> httpx2.Response:
    """A streamed response, as the API sends it."""
    text = output if isinstance(output, str) else json.dumps(output)
    message: dict[str, Any] = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "test",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": input_tokens, "output_tokens": 1},
    }
    events: list[dict[str, Any]] = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "text_delta", "text": text},
        },
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": output_tokens},
        },
        {"type": "message_stop"},
    ]
    body = "".join(f"event: {item['type']}\ndata: {json.dumps(item)}\n\n" for item in events)
    return httpx2.Response(200, text=body, headers={"content-type": "text/event-stream"})


def fake_client(handle: Callable[[httpx2.Request], httpx2.Response]) -> Claude:
    return Claude(
        AsyncAnthropic(
            api_key="not-a-real-key",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle)),
        )
    )
