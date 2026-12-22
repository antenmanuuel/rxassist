from datetime import date, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from rxassist_api.dependencies import SessionDependency
from rxassist_core import catalog
from rxassist_core.facets import FormGroup, ProductKind
from rxassist_core.models import LabelCategory, LabelVersion

# Largest value PostgreSQL accepts for these columns and offsets.
MAX_INTEGER = 2**31 - 1

router = APIRouter(prefix="/api/v1", tags=["labels"])

VersionQuery = Annotated[
    int | None, Query(ge=1, le=MAX_INTEGER, description="Defaults to the current version")
]


class ErrorResponse(BaseModel):
    detail: str


NOT_FOUND: dict[int | str, dict[str, Any]] = {status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}}


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MedicationItem(Response):
    rxcui: str
    name: str
    label_count: int
    categories: list[LabelCategory]
    brands: list[str] = Field(description="A few well-known names for this ingredient")


class MedicationList(Response):
    items: list[MedicationItem]
    total: int


class MedicationSearchRequest(BaseModel):
    search: str = Field(max_length=100, description="Part of an ingredient or product name")
    category: LabelCategory | None = None
    kind: ProductKind | None = None
    form: FormGroup | None = None
    manufacturer: str | None = Field(
        default=None, max_length=200, description="A name from the list of manufacturers"
    )
    limit: int = Field(default=25, ge=1, le=100)


class ManufacturerItem(Response):
    name: str
    label_count: int


class ProductItem(Response):
    ndc: str | None
    name: str
    generic_name: str | None
    dosage_form: str | None
    strength: str | None
    routes: list[str]


class VersionItem(Response):
    version: int
    effective_date: date
    retrieved_at: datetime
    source_url: str


class LabelDetail(VersionItem):
    set_id: UUID
    category: LabelCategory
    title: str
    manufacturer: str
    products: list[ProductItem]


class MedicationDetail(Response):
    rxcui: str
    name: str
    brand_names: list[str]
    labels: list[LabelDetail]


class SectionItem(Response):
    position: int
    parent_position: int | None
    depth: int
    loinc_code: str | None
    number: str | None
    title: str | None
    text: str


class SectionList(Response):
    version: int
    items: list[SectionItem]


def _label_detail(version: LabelVersion) -> LabelDetail:
    return LabelDetail(
        set_id=version.label.set_id,
        version=version.version,
        category=version.category,
        title=version.title,
        manufacturer=version.manufacturer,
        effective_date=version.effective_date,
        retrieved_at=version.retrieved_at,
        source_url=version.source_url,
        products=[ProductItem.model_validate(product) for product in version.products],
    )


async def _find_version(
    session: SessionDependency, set_id: UUID, version: int | None
) -> LabelVersion:
    found = await catalog.get_label_version(session, set_id, version)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Label version not found")
    return found


@router.get("/medications", summary="List or search medications")
async def list_medications(
    session: SessionDependency,
    search: Annotated[
        str | None, Query(max_length=100, description="Part of an ingredient or product name")
    ] = None,
    category: LabelCategory | None = None,
    kind: ProductKind | None = None,
    form: FormGroup | None = None,
    manufacturer: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_INTEGER)] = 0,
) -> MedicationList:
    # PostgreSQL text cannot hold null characters.
    term = search.replace("\x00", "").strip() if search else None
    page = await catalog.search_medications(
        session,
        term,
        category=category,
        kind=kind,
        form=form,
        manufacturer=manufacturer.replace("\x00", "") if manufacturer else None,
        limit=limit,
        offset=offset,
    )
    return MedicationList.model_validate(page)


# The same search by POST. People may type a question here, and addresses end up in logs.
@router.post("/medications/search", summary="Search medications without using the address")
async def search_medications(
    request: MedicationSearchRequest, session: SessionDependency
) -> MedicationList:
    return await list_medications(
        session,
        search=request.search,
        category=request.category,
        kind=request.kind,
        form=request.form,
        manufacturer=request.manufacturer,
        limit=request.limit,
    )


@router.get("/manufacturers", summary="List the manufacturers of the current labels")
async def list_manufacturers(session: SessionDependency) -> list[ManufacturerItem]:
    return [ManufacturerItem.model_validate(item) for item in await catalog.list_companies(session)]


@router.get(
    "/medications/{rxcui}", summary="Get a medication and its current labels", responses=NOT_FOUND
)
async def get_medication(rxcui: str, session: SessionDependency) -> MedicationDetail:
    # RxNorm codes are numbers. Anything else cannot exist.
    medication = await catalog.get_medication(session, rxcui) if rxcui.isdecimal() else None
    if medication is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medication not found")
    labels = await catalog.current_labels(session, medication)
    return MedicationDetail(
        rxcui=medication.rxcui,
        name=medication.name,
        brand_names=medication.brand_names,
        labels=[_label_detail(label) for label in labels],
    )


@router.get("/labels/{set_id}", summary="Get one version of a label", responses=NOT_FOUND)
async def get_label(
    set_id: UUID, session: SessionDependency, version: VersionQuery = None
) -> LabelDetail:
    return _label_detail(await _find_version(session, set_id, version))


@router.get(
    "/labels/{set_id}/versions", summary="List the stored versions of a label", responses=NOT_FOUND
)
async def list_versions(set_id: UUID, session: SessionDependency) -> list[VersionItem]:
    versions = await catalog.list_versions(session, set_id)
    if not versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Label not found")
    return [VersionItem.model_validate(version) for version in versions]


@router.get("/labels/{set_id}/sections", summary="Get the sections of a label", responses=NOT_FOUND)
async def list_sections(
    set_id: UUID, session: SessionDependency, version: VersionQuery = None
) -> SectionList:
    found = await _find_version(session, set_id, version)
    sections = await catalog.list_sections(session, found)
    return SectionList(
        version=found.version,
        items=[SectionItem.model_validate(section) for section in sections],
    )
