from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from rxassist_api.dependencies import SearcherDependency, SessionDependency
from rxassist_api.labels import ErrorResponse
from rxassist_core.models import LabelCategory
from rxassist_core.retrieval.local_model import ModelNotAvailableError
from rxassist_core.retrieval.search import IndexNotReadyError, SearchMethod
from rxassist_core.retrieval.word_index import WordSearchUnavailableError

router = APIRouter(prefix="/api/v1", tags=["search"])

NOT_READY: dict[int | str, dict[str, Any]] = {
    status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse}
}


def _without_null_characters(value: str) -> str:
    # PostgreSQL text cannot hold them.
    return value.replace("\x00", " ")


QuestionText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
    AfterValidator(_without_null_characters),
]


class SearchRequest(BaseModel):
    question: QuestionText
    method: SearchMethod = SearchMethod.RERANKED
    set_id: UUID | None = Field(default=None, description="Search one label only")
    match_medication: bool = Field(
        default=True, description="Search only the labels of medications named in the question"
    )
    limit: int = Field(default=5, ge=1, le=20)


class PassageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    set_id: UUID
    version: int
    category: LabelCategory
    label_title: str
    manufacturer: str
    section_position: int
    headings: str
    text: str
    start_offset: int
    end_offset: int
    score: float


class SearchResults(BaseModel):
    method: SearchMethod
    medications: list[str] = Field(description="Set if only their labels were searched")
    complete: bool = Field(description="False if word search was unavailable and left out")
    items: list[PassageItem]


# POST keeps the question, which may be about someone's health, out of addresses and logs.
@router.post("/search", summary="Find label passages for a question", responses=NOT_READY)
async def search(
    request: SearchRequest, session: SessionDependency, searcher: SearcherDependency
) -> SearchResults:
    try:
        outcome = await searcher.search(
            session,
            request.question,
            method=request.method,
            set_id=request.set_id,
            match_medication=request.match_medication,
            limit=request.limit,
        )
    except (
        IndexNotReadyError,
        ModelNotAvailableError,
        WordSearchUnavailableError,
    ) as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    return SearchResults(
        method=request.method,
        medications=outcome.medications,
        complete=outcome.complete,
        items=[PassageItem.model_validate(passage) for passage in outcome.passages],
    )
