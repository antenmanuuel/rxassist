"""The assistant with each company's real LangChain package, against a server on this computer."""

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest
from mcp_data import open_test_app
from search_data import FIRST
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from rxassist_agent import assistant as assistant_module
from rxassist_agent.assistant import Assistant, AssistantAnswer, ToolFinished
from rxassist_agent.chat_models import create_model
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.generation.spending import PRICES
from rxassist_core.generation.writer import ModelRefusedError, ModelUnavailableError
from rxassist_core.models import ModelCall
from rxassist_mcp.server import create_server

pytestmark = pytest.mark.integration

ARGUMENTS = {"set_id": str(FIRST), "position": 3}
REPORT = json.dumps(
    {
        "decision": "answer",
        "statements": [
            {
                "text": "Alpha has to stay dry.",
                "citations": [{"quote": "Keep it dry.", "set_id": str(FIRST)}],
            }
        ],
        "fully_answered": True,
    }
)

COMPANIES = {
    "anthropic": ("claude-sonnet-5-6", "ANTHROPIC_BASE_URL"),
    "openai": ("gpt-6.2-sol", "OPENAI_BASE_URL"),
    "google": ("gemini-3.8-flash", "GOOGLE_GEMINI_BASE_URL"),
}

type Event = dict[str, Any]


def _claude(step: str) -> list[Event]:
    if step == "tool":
        block = {"type": "tool_use", "id": "toolu_1", "name": "get_label_section", "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(ARGUMENTS)}
    else:
        block = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": REPORT if step == "report" else ""}
    message: Event = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "test",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 1},
    }
    reason = {"tool": "tool_use", "report": "end_turn", "refusal": "refusal"}[step]
    return [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": reason, "stop_sequence": None},
            "usage": {"input_tokens": 1000, "output_tokens": 100},
        },
        {"type": "message_stop"},
    ]


def _gpt(step: str) -> list[Event]:
    if step == "tool":
        started: Event = {
            "id": "fc_1",
            "type": "function_call",
            "call_id": "call_1",
            "name": "get_label_section",
            "arguments": "",
            "status": "in_progress",
        }
        finished = {**started, "arguments": json.dumps(ARGUMENTS), "status": "completed"}
        middle: list[Event] = [
            {
                "type": "response.function_call_arguments.delta",
                "item_id": "fc_1",
                "output_index": 0,
                "delta": json.dumps(ARGUMENTS),
            }
        ]
    else:
        text = REPORT if step == "report" else "No."
        kind = "output_text" if step == "report" else "refusal"
        key = "text" if step == "report" else "refusal"
        place = {"item_id": "msg_1", "output_index": 0, "content_index": 0}
        part: Event = {"type": kind, key: text}
        empty: Event = {"type": kind, key: ""}
        if step == "report":
            part["annotations"] = empty["annotations"] = []
        started = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "status": "in_progress",
            "content": [],
        }
        finished = {**started, "status": "completed", "content": [part]}
        middle = [
            {"type": "response.content_part.added", **place, "part": empty},
            {"type": f"response.{kind}.delta", **place, "delta": text, "logprobs": []},
            {"type": f"response.{kind}.done", **place, key: text, "logprobs": []},
            {"type": "response.content_part.done", **place, "part": part},
        ]
    response: Event = {
        "id": "resp_1",
        "object": "response",
        "created_at": 0,
        "model": "gpt-6.2-sol",
        "status": "in_progress",
        "output": [],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
    }
    usage = {
        "input_tokens": 1000,
        "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
        "output_tokens": 100,
        "output_tokens_details": {"reasoning_tokens": 0},
        "total_tokens": 1100,
    }
    done = {**response, "status": "completed", "output": [finished], "usage": usage}
    events: list[Event] = [
        {"type": "response.created", "response": response},
        {"type": "response.output_item.added", "output_index": 0, "item": started},
        *middle,
        {"type": "response.output_item.done", "output_index": 0, "item": finished},
        {"type": "response.completed", "response": done},
    ]
    return [{**event, "sequence_number": number} for number, event in enumerate(events)]


def _gemini(step: str) -> list[Event]:
    part: Event = {"text": REPORT if step == "report" else ""}
    if step == "tool":
        part = {
            "functionCall": {"name": "get_label_section", "args": ARGUMENTS},
            "thoughtSignature": "c2lnbmF0dXJl",
        }
    return [
        {
            "candidates": [
                {
                    "content": {"role": "model", "parts": [part]},
                    "finishReason": "SAFETY" if step == "refusal" else "STOP",
                    "index": 0,
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 1000,
                "candidatesTokenCount": 60,
                "thoughtsTokenCount": 40,
                "totalTokenCount": 1100,
            },
        }
    ]


REPLIES = {"anthropic": _claude, "openai": _gpt, "google": _gemini}


@dataclass
class Server:
    url: str = ""
    requests: list[dict[str, Any]] = field(default_factory=list)


@contextmanager
def serve(company: str, steps: list[str | int]) -> Iterator[Server]:
    """Send one reply for each request. A number is an error with that status."""
    server = Server()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            step = steps[min(len(server.requests), len(steps) - 1)]
            server.requests.append(body)
            if isinstance(step, int):
                error = {"code": step, "status": "BAD", "type": "bad", "message": "private rash"}
                text, kind = json.dumps({"type": "error", "error": error}), "application/json"
                self.send_response(step)
            else:
                text = "".join(
                    (f"event: {event['type']}\n" if "type" in event else "")
                    + f"data: {json.dumps(event)}\n\n"
                    for event in REPLIES[company](step)
                )
                kind = "text/event-stream"
                self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(text.encode())))
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *_: Any) -> None:
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.url = f"http://127.0.0.1:{http.server_port}"
    Thread(target=http.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        http.shutdown()
        http.server_close()


@pytest.fixture(params=COMPANIES)
def company(request: pytest.FixtureRequest) -> str:
    return str(request.param)


def ask(
    company: str, steps: list[str | int], monkeypatch: pytest.MonkeyPatch
) -> tuple[list[Any] | Exception, Server, list[ModelCall]]:
    model, address = COMPANIES[company]
    monkeypatch.setenv(f"RXASSIST_{company.upper()}_API_KEY", "not-a-real-key")
    get_settings.cache_clear()

    async def go() -> tuple[list[Any] | Exception, list[ModelCall]]:
        settings = get_settings()
        assert settings.answer_model == model
        engine = create_engine(settings)
        try:
            assistant = Assistant(
                engine, create_server(open_test_app), settings, create_model(settings)
            )
            result: list[Any] | Exception
            try:
                result = [event async for event in assistant.answer("How do I store Alpha?")]
            except Exception as error:
                result = error
            async with AsyncSession(engine) as session:
                calls = list(await session.scalars(select(ModelCall).order_by(ModelCall.id)))
            return result, calls
        finally:
            await engine.dispose()

    with serve(company, steps) as server:
        monkeypatch.setenv(address, server.url)
        result, calls = asyncio.run(go())
    return result, server, calls


def test_a_tool_is_used_and_the_answer_is_checked(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch, company: str
) -> None:
    result, server, calls = ask(company, ["tool", "report"], monkeypatch)

    assert isinstance(result, list), result
    assert [event.ok for event in result if isinstance(event, ToolFinished)] == [True]
    final = result[-1]
    assert isinstance(final, AssistantAnswer)
    assert [item.text for item in final.answer.statements] == ["Alpha has to stay dry."]
    # The label text went back to the model.
    assert "Keep it dry." in json.dumps(server.requests[1])

    price = PRICES[COMPANIES[company][0]]
    assert [call.outcome for call in calls] == ["tool_call", "stop"]
    assert [call.cost_usd for call in calls] == [price.cost(1000, 100)] * 2
    if company == "openai":
        for body in server.requests:
            assert body["store"] is False
            assert body["prompt_cache_options"] == {"mode": "explicit"}
            assert body["max_output_tokens"] == 8000


def test_the_last_call_may_not_use_tools(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch, company: str
) -> None:
    monkeypatch.setattr(assistant_module, "MAX_MODEL_CALLS", 2)
    result, server, _ = ask(company, ["tool", "report"], monkeypatch)

    assert isinstance(result, list), result
    body = server.requests[1]
    if company == "google":
        assert body["toolConfig"]["functionCallingConfig"]["mode"] == "NONE"
    else:
        assert body["tool_choice"] == ({"type": "none"} if company == "anthropic" else "none")


@pytest.mark.parametrize("status", [400, 429, 503])
def test_a_rejected_request_is_not_repeated_paid_or_quoted(
    indexed_database: str,
    monkeypatch: pytest.MonkeyPatch,
    company: str,
    status: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    result, server, calls = ask(company, [status], monkeypatch)

    assert isinstance(result, ModelUnavailableError)
    assert "private" not in str(result) + caplog.text
    assert len(server.requests) == 1
    assert [(call.outcome, call.cost_usd) for call in calls] == [("rejected", Decimal(0))]


def test_a_refusal_is_not_an_answer(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch, company: str
) -> None:
    result, _, calls = ask(company, ["refusal"], monkeypatch)

    assert isinstance(result, ModelRefusedError), result
    assert calls[0].cost_usd > 0


def test_optional_arguments_of_tools_stay_optional(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OpenAI's strict mode would reject our tools, because it wants every argument filled in."""
    _, server, _ = ask("openai", ["report"], monkeypatch)

    tools = server.requests[0]["tools"]
    assert len(tools) == 8
    assert all(tool["strict"] is False for tool in tools)
