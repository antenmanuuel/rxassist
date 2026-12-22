from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from rxassist_api.dependencies import SessionDependency
from rxassist_api.search import QuestionText
from rxassist_core.symptoms import Need, suggest

router = APIRouter(prefix="/api/v1", tags=["suggestions"])


class SuggestionRequest(BaseModel):
    question: QuestionText


class OtcProductItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    set_id: UUID
    version: int
    title: str
    manufacturer: str


class OptionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingredients: list[str]
    products: list[OtcProductItem] = Field(description="The texts are from the first one")
    uses: str
    do_not_use: str | None
    ask_before_use: str | None
    warnings: str | None = Field(description="General warnings, such as an allergy alert")


class DangerSignItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    label_title: str
    set_id: UUID
    version: int
    section_position: int


class SuggestionList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    need: Need
    symptoms: list[str]
    options: list[OptionItem]
    danger_signs: list[DangerSignItem] = Field(
        description="From the labels: see a doctor before using a product"
    )


# POST keeps symptoms out of addresses and logs.
@router.post("/suggestions", summary="Over-the-counter products labeled for a symptom")
async def suggestions(request: SuggestionRequest, session: SessionDependency) -> SuggestionList:
    return SuggestionList.model_validate(await suggest(session, request.question))
