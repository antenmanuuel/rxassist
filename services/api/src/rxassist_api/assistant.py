"""The assistant that chooses its own tools."""

from collections.abc import AsyncIterable
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.sse import EventSourceResponse
from pydantic import BaseModel, ConfigDict, Field

from rxassist_agent.assistant import Assistant, AssistantAnswer, ToolStarted
from rxassist_api.answers import AnswerEvent, FailedEvent, present
from rxassist_api.search import QuestionText
from rxassist_core.generation.claude import (
    ClaudeRefusedError,
    ClaudeUnavailableError,
    UnusableOutputError,
)
from rxassist_core.generation.spending import SpendingLimitError
from rxassist_core.symptoms import Need

router = APIRouter(prefix="/api/v1", tags=["assistant"])


class AssistantRequest(BaseModel):
    question: QuestionText


class ToolStartedEvent(BaseModel):
    type: Literal["tool_started"] = "tool_started"
    id: str
    name: str
    arguments: dict[str, Any]


class ToolFinishedEvent(BaseModel):
    type: Literal["tool_finished"] = "tool_finished"
    id: str
    ok: bool


class NearbyStore(BaseModel):
    chain: str
    name: str
    address: str
    phone: str | None
    website: str | None
    miles: float


class StoredVersion(BaseModel):
    version: int
    effective_date: date


class StoredHistory(BaseModel):
    set_id: UUID
    versions: list[StoredVersion]


class DangerSignText(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    label_title: str
    set_id: UUID
    version: int
    section_position: int


class AssistantAnswerEvent(BaseModel):
    type: Literal["assistant_answer"] = "assistant_answer"
    need: Need = Field(description="Set by fixed rules. An emergency never reaches the assistant")
    answer: AnswerEvent
    stores: list[NearbyStore] = Field(description="Copied from the tool result")
    histories: list[StoredHistory] = Field(description="Copied from the tool result")
    danger_signs: list[DangerSignText] = Field(description="Copied from the labels")


AssistantStreamEvent = Annotated[
    ToolStartedEvent | ToolFinishedEvent | AssistantAnswerEvent | FailedEvent,
    Field(discriminator="type"),
]


@router.post(
    "/assistant",
    summary="Answer a question with tools that the assistant chooses",
    response_class=EventSourceResponse,
)
async def ask(body: AssistantRequest, request: Request) -> AsyncIterable[AssistantStreamEvent]:
    """Send each tool call, then one answer or one failure. Unchecked text is never sent."""
    assistant: Assistant = request.app.state.assistant
    try:
        async for event in assistant.answer(body.question):
            if isinstance(event, AssistantAnswer):
                yield _present(event)
            elif isinstance(event, ToolStarted):
                yield ToolStartedEvent(id=event.id, name=event.name, arguments=event.arguments)
            else:
                yield ToolFinishedEvent(id=event.id, ok=event.ok)
    except ClaudeUnavailableError:
        yield FailedEvent(reason="claude_unavailable")
    except SpendingLimitError:
        yield FailedEvent(reason="spending_limit")
    except ClaudeRefusedError:
        yield FailedEvent(reason="refused")
    except (UnusableOutputError, TimeoutError):
        yield FailedEvent(reason="unusable")


def _present(result: AssistantAnswer) -> AssistantAnswerEvent:
    return AssistantAnswerEvent(
        need=result.need,
        answer=present(result.answer),
        stores=[NearbyStore.model_validate(store) for store in result.stores],
        histories=[StoredHistory.model_validate(history) for history in result.histories],
        danger_signs=[DangerSignText.model_validate(sign) for sign in result.danger_signs],
    )
