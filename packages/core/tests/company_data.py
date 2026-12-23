"""Replies of OpenAI and Google that never leave the test process. Claude is in claude_data."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
from openai import AsyncOpenAI

from rxassist_core.generation.gemini import Gemini, create_client
from rxassist_core.generation.gpt import Gpt


def stream(*events: dict[str, Any]) -> httpx2.Response:
    body = "".join(
        (f"event: {event['type']}\n" if "type" in event else "") + f"data: {json.dumps(event)}\n\n"
        for event in events
    )
    return httpx2.Response(200, text=body, headers={"content-type": "text/event-stream"})


def _text(output: object) -> str:
    return output if isinstance(output, str) else json.dumps(output)


def gpt_reply(
    output: object, ending: str = "completed", output_tokens: int = 100
) -> httpx2.Response:
    part: dict[str, Any] = {"type": "output_text", "text": _text(output), "annotations": []}
    if ending == "refusal":
        part = {"type": "refusal", "refusal": "No."}
    cut = ending == "max_output_tokens"
    status = "incomplete" if cut else "completed"
    response = {
        "id": "resp_test",
        "object": "response",
        "created_at": 0,
        "model": "test",
        "status": status,
        "incomplete_details": {"reason": ending} if cut else None,
        "output": [
            {
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "status": status,
                "content": [part],
            }
        ],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
        "usage": {
            "input_tokens": 1000,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens": output_tokens,
            "output_tokens_details": {"reasoning_tokens": 40},
            "total_tokens": 1000 + output_tokens,
        },
    }
    return stream({"type": f"response.{status}", "sequence_number": 0, "response": response})


def gemini_reply(output: object, ending: str = "STOP", output_tokens: int = 100) -> httpx2.Response:
    if ending == "blocked":
        return stream(
            {
                "promptFeedback": {"blockReason": "SAFETY"},
                "usageMetadata": {"promptTokenCount": 1000},
            }
        )
    return stream(
        {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [{"text": "Thinking.", "thought": True}, {"text": _text(output)}],
                    },
                    "finishReason": ending,
                }
            ],
            # Google counts thinking separately and bills it as output.
            "usageMetadata": {
                "promptTokenCount": 1000,
                "candidatesTokenCount": output_tokens - 40,
                "thoughtsTokenCount": 40,
            },
        }
    )


def fake_gpt(handle: Callable[[httpx2.Request], httpx2.Response]) -> Gpt:
    return Gpt(
        AsyncOpenAI(
            api_key="not-a-real-key",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle)),
        )
    )


def fake_gemini(handle: Callable[[httpx2.Request], httpx2.Response]) -> Gemini:
    return Gemini(create_client("not-a-real-key", httpx2.MockTransport(handle)))
