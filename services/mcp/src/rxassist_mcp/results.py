"""What the tools return. Assistants see these fields and their descriptions."""

from datetime import date, datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from rxassist_core.models import LabelCategory, LabelVersion
from rxassist_core.symptoms import Need


class Result(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MedicationItem(Result):
    rxcui: str = Field(description="RxNorm code of the active ingredient")
    name: str
    label_count: int = Field(description="Labels stored here that contain it")


class LabelReference(Result):
    set_id: UUID = Field(description="Permanent ID of the label. Other tools need it")
    version: int
    category: LabelCategory
    title: str
    manufacturer: str
    products: list[str]

    @classmethod
    def from_version(cls, version: LabelVersion) -> Self:
        return cls(
            set_id=version.label.set_id,
            version=version.version,
            category=version.category,
            title=version.title,
            manufacturer=version.manufacturer,
            products=sorted({product.name for product in version.products}),
        )


class MedicationMatch(MedicationItem):
    labels: list[LabelReference]


class MedicationMatches(Result):
    items: list[MedicationMatch]
    total: int = Field(description="Can be more than the items returned")


class ResolvedIngredient(Result):
    rxcui: str
    name: str
    has_labels: bool = Field(description="Whether RxAssist stores a label that contains it")


class ResolvedMedication(Result):
    ingredients: list[ResolvedIngredient] = Field(description="Empty if RxNorm has no exact match")
    source_url: str


class SourceMetadata(Result):
    source_id: str = Field(description="Identifies one version of one label")
    set_id: UUID
    version: int
    is_current: bool = Field(description="Whether this is the newest version stored here")
    category: LabelCategory = Field(description="otc means sold without a prescription")
    title: str
    manufacturer: str
    effective_date: date
    retrieved_at: datetime
    source_url: str = Field(description="Where the original document came from")
    content_hash: str = Field(description="SHA-256 of the original document")


class ProductItem(Result):
    ndc: str | None
    name: str
    generic_name: str | None
    dosage_form: str | None
    strength: str | None
    routes: list[str]


class SectionHeading(Result):
    position: int = Field(description="Identifies the section within this version")
    depth: int
    number: str | None
    title: str | None
    characters: int


class LabelOutline(Result):
    source: SourceMetadata
    products: list[ProductItem]
    sections: list[SectionHeading] = Field(description="Read their text with get_label_section")


class SectionText(Result):
    position: int
    number: str | None
    title: str | None
    text: str
    start_offset: int = Field(description="Where this text starts within the section")
    end_offset: int
    is_complete: bool = Field(
        description="If false, read on with this position and start set to end_offset"
    )


class LabelSection(Result):
    source: SourceMetadata
    sections: list[SectionText] = Field(description="The section, then its subsections")
    not_included: list[int] = Field(description="Positions of subsections left out for length")


class LabelComparison(Result):
    topic: str
    labels: list[LabelSection] = Field(
        description="In the order requested. No sections means the label has none on this topic"
    )


class PassageItem(Result):
    source_id: str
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


class SearchResults(Result):
    items: list[PassageItem] = Field(
        description="Closest passages first. They may not answer the question"
    )
    medications: list[str] = Field(description="Set if only their labels were searched")
    complete: bool = Field(description="False if word search was unavailable and left out")


class VersionItem(Result):
    source_id: str
    version: int
    effective_date: date
    retrieved_at: datetime
    source_url: str


class LabelHistory(Result):
    set_id: UUID
    versions: list[VersionItem] = Field(
        description="Newest first. Only versions stored here, which may not be all published ones"
    )


class QuoteLocation(Result):
    section_position: int
    section_title: str | None
    start_offset: int
    end_offset: int
    text: str = Field(description="The words as they are in the label")


class CitationCheck(Result):
    found: bool = Field(description="Whether the label contains the quote")
    source: SourceMetadata
    locations: list[QuoteLocation]


class OtcProductItem(Result):
    set_id: UUID
    version: int
    title: str
    manufacturer: str


class OtcOption(Result):
    ingredients: list[str]
    products: list[OtcProductItem] = Field(description="The texts are from the first one")
    uses: str
    warnings: str | None = Field(description="General warnings, such as an allergy alert")
    do_not_use: str | None
    ask_before_use: str | None


class DangerSignItem(Result):
    text: str
    label_title: str
    set_id: UUID
    version: int
    section_position: int


class OtcOptions(Result):
    need: Need = Field(description="What the question calls for. Only options comes with a list")
    guidance: str = Field(description="What to tell the person first")
    symptoms: list[str]
    danger_signs: list[DangerSignItem] = Field(
        description="From the labels: see a doctor before using a product"
    )
    options: list[OtcOption] = Field(
        description="Simpler products first, then by name. The order is not a recommendation"
    )


class StoreItem(Result):
    chain: str
    name: str
    address: str
    phone: str | None
    website: str | None
    miles: float = Field(description="In a straight line from the middle of the ZIP code area")


class NearbyStores(Result):
    stores: list[StoreItem]
    note: str
