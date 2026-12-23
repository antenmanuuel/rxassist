from collections.abc import AsyncIterable
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse
from pydantic import BaseModel, Field

from rxassist_api.dependencies import AnswererDependency
from rxassist_api.search import QuestionText
from rxassist_core.config import get_settings
from rxassist_core.generation.answers import Answer, Decision, Stage
from rxassist_core.generation.providers import company_of
from rxassist_core.generation.spending import SpendingLimitError
from rxassist_core.generation.writer import (
    ModelRefusedError,
    ModelUnavailableError,
    UnusableOutputError,
)
from rxassist_core.retrieval.local_model import ModelNotAvailableError
from rxassist_core.retrieval.search import IndexNotReadyError

router = APIRouter(prefix="/api/v1", tags=["answers"])


class AnswerRequest(BaseModel):
    question: QuestionText
    match_medication: bool = Field(
        default=True, description="Use only the labels of medications named in the question"
    )


class Source(BaseModel):
    number: int = Field(description="Citations refer to this number")
    set_id: UUID
    version: int
    label_title: str
    manufacturer: str
    section_position: int
    headings: str


class CitationItem(BaseModel):
    source: int
    quote: str = Field(description="Exactly as it is in the label")
    start_offset: int
    end_offset: int


class StatementItem(BaseModel):
    text: str
    ingredients: list[str] = Field(
        description="Set if this is about one of several products for a symptom"
    )
    brand: str | None = Field(description="A well-known product with the same ingredients")
    citations: list[CitationItem]


class ProgressEvent(BaseModel):
    type: Literal["progress"] = "progress"
    stage: Stage


class AnswerEvent(BaseModel):
    type: Literal["answer"] = "answer"
    decision: Decision
    statements: list[StatementItem]
    sources: list[Source] = Field(description="Only the sources that a statement cites")
    removed: int = Field(
        description="Statements left out because their citations failed the checks"
    )
    fully_answered: bool
    medications: list[str] = Field(description="Set if only their labels were used")
    complete: bool = Field(description="False if word search was unavailable and left out")
    model: str | None


class FailedEvent(BaseModel):
    type: Literal["failed"] = "failed"
    reason: Literal[
        "search_unavailable", "model_unavailable", "spending_limit", "refused", "unusable"
    ]


AnswerStreamEvent = Annotated[
    ProgressEvent | AnswerEvent | FailedEvent, Field(discriminator="type")
]


class WriterInfo(BaseModel):
    assistant: str = Field(description="What people call the model, such as Claude")
    company: str = Field(description="Who receives the question")


@router.get("/writer", summary="Which AI writes the answers")
async def writer() -> WriterInfo:
    """So that a page can say where a question goes before someone asks it."""
    company = company_of(get_settings().answer_model)
    return WriterInfo(assistant=company.assistant, company=company.name)


@router.post(
    "/answers",
    summary="Answer a question from the labels, with checked citations",
    response_class=EventSourceResponse,
)
async def answer(
    request: AnswerRequest, answerer: AnswererDependency
) -> AsyncIterable[AnswerStreamEvent]:
    """Send progress, then one answer or one failure. Unchecked text is never sent."""
    try:
        async for event in answerer.answer(
            request.question, match_medication=request.match_medication
        ):
            if isinstance(event, Answer):
                yield present(event)
            else:
                yield ProgressEvent(stage=event)
    except (IndexNotReadyError, ModelNotAvailableError):
        yield FailedEvent(reason="search_unavailable")
    except ModelUnavailableError:
        yield FailedEvent(reason="model_unavailable")
    except SpendingLimitError:
        yield FailedEvent(reason="spending_limit")
    except ModelRefusedError:
        yield FailedEvent(reason="refused")
    except (UnusableOutputError, TimeoutError):
        yield FailedEvent(reason="unusable")


def present(answer: Answer) -> AnswerEvent:
    """Number the cited passages in the order in which the reader meets them."""
    numbers: dict[int, int] = {}
    for statement in answer.statements:
        for citation in statement.citations:
            numbers.setdefault(citation.passage, len(numbers) + 1)
    return AnswerEvent(
        decision=answer.decision,
        statements=[
            StatementItem(
                text=statement.text,
                ingredients=statement.ingredients,
                brand=statement.brand,
                citations=[
                    CitationItem(
                        source=numbers[citation.passage],
                        quote=citation.quote,
                        start_offset=citation.start_offset,
                        end_offset=citation.end_offset,
                    )
                    for citation in statement.citations
                ],
            )
            for statement in answer.statements
        ],
        sources=[
            Source(
                number=number,
                set_id=passage.set_id,
                version=passage.version,
                label_title=passage.label_title,
                manufacturer=passage.manufacturer,
                section_position=passage.section_position,
                headings=passage.headings,
            )
            for index, number in numbers.items()
            for passage in [answer.passages[index]]
        ],
        removed=len(answer.problems),
        fully_answered=answer.fully_answered,
        medications=answer.medications,
        complete=answer.complete,
        model=answer.model,
    )
