"""Read labels through the shared catalog and shape them for assistants."""

from collections.abc import Sequence
from enum import StrEnum
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from rxassist_core import catalog
from rxassist_core.models import LabelVersion, Section
from rxassist_core.quotes import find_quote
from rxassist_mcp.results import (
    CitationCheck,
    LabelComparison,
    LabelHistory,
    LabelOutline,
    LabelReference,
    LabelSection,
    MedicationMatch,
    MedicationMatches,
    ProductItem,
    QuoteLocation,
    SectionHeading,
    SectionText,
    SourceMetadata,
    VersionItem,
)

# About 5,000 tokens. Assistants refuse or cut results that are much longer.
MAX_CHARACTERS = 20_000
MAX_LOCATIONS = 5


class NotStoredError(Exception):
    """RxAssist does not have what was asked for."""


class Topic(StrEnum):
    BOXED_WARNING = "boxed_warning"
    INDICATIONS = "indications"
    DOSAGE = "dosage"
    CONTRAINDICATIONS = "contraindications"
    WARNINGS = "warnings"
    ADVERSE_REACTIONS = "adverse_reactions"
    INTERACTIONS = "interactions"
    SPECIFIC_POPULATIONS = "specific_populations"
    OVERDOSAGE = "overdosage"
    STOP_USE = "stop_use"


# LOINC codes mark the same section in every label. Older labels and the Drug Facts of
# over-the-counter products use other codes. Only Drug Facts say when to stop.
TOPIC_CODES = {
    Topic.BOXED_WARNING: {"34066-1"},
    Topic.INDICATIONS: {"34067-9"},
    Topic.DOSAGE: {"34068-7"},
    Topic.CONTRAINDICATIONS: {"34070-3", "50570-1"},
    Topic.WARNINGS: {"43685-7", "34071-1", "42232-9"},
    Topic.ADVERSE_REACTIONS: {"34084-4"},
    Topic.INTERACTIONS: {"34073-7", "50568-5"},
    Topic.SPECIFIC_POPULATIONS: {"43684-0"},
    Topic.OVERDOSAGE: {"34088-5", "50565-1"},
    Topic.STOP_USE: {"50566-9"},
}


def source_id(set_id: UUID, version: int) -> str:
    return f"{set_id}.{version}"


async def find_version(session: AsyncSession, set_id: UUID, version: int | None) -> LabelVersion:
    found = await catalog.get_label_version(session, set_id, version)
    if found is None:
        raise NotStoredError(
            "No such label or version here. Use search_medications to find labels, "
            "or get_label_history to see the stored versions."
        )
    return found


async def describe_source(session: AsyncSession, version: LabelVersion) -> SourceMetadata:
    newest = await catalog.get_label_version(session, version.label.set_id)
    return SourceMetadata(
        source_id=source_id(version.label.set_id, version.version),
        set_id=version.label.set_id,
        version=version.version,
        is_current=newest is not None and newest.version == version.version,
        category=version.category,
        title=version.title,
        manufacturer=version.manufacturer,
        effective_date=version.effective_date,
        retrieved_at=version.retrieved_at,
        source_url=version.source_url,
        content_hash=version.content_hash,
    )


async def find_medications(
    session: AsyncSession, name: str | None, limit: int
) -> MedicationMatches:
    page = await catalog.search_medications(session, name, limit=limit, offset=0)
    items = []
    for item in page.items:
        medication = await catalog.get_medication(session, item.rxcui)
        versions = await catalog.current_labels(session, medication) if medication else []
        labels = [LabelReference.from_version(version) for version in versions]
        items.append(
            MedicationMatch(
                rxcui=item.rxcui, name=item.name, label_count=item.label_count, labels=labels
            )
        )
    return MedicationMatches(items=items, total=page.total)


async def outline(session: AsyncSession, set_id: UUID, version: int | None) -> LabelOutline:
    found = await find_version(session, set_id, version)
    sections = await catalog.list_sections(session, found)
    return LabelOutline(
        source=await describe_source(session, found),
        products=[ProductItem.model_validate(product) for product in found.products],
        sections=[
            SectionHeading(
                position=section.position,
                depth=section.depth,
                number=section.number,
                title=section.title,
                characters=len(section.text),
            )
            for section in sections
        ],
    )


async def read_section(
    session: AsyncSession, set_id: UUID, position: int, version: int | None, start: int = 0
) -> LabelSection:
    found = await find_version(session, set_id, version)
    sections = catalog.with_subsections(await catalog.list_sections(session, found), position)
    if not sections:
        raise NotStoredError("No such section. Use get_drug_label to see the sections.")
    if start > len(sections[0].text):
        raise NotStoredError("start is after the end of the section.")
    texts, left_out = _fit(sections, MAX_CHARACTERS, start)
    source = await describe_source(session, found)
    return LabelSection(source=source, sections=texts, not_included=left_out)


async def compare(session: AsyncSession, set_ids: Sequence[UUID], topic: Topic) -> LabelComparison:
    labels = []
    for set_id in set_ids:
        found = await find_version(session, set_id, None)
        sections = await catalog.list_sections(session, found)
        on_topic = {
            item.position: item
            for section in sections
            if section.loinc_code in TOPIC_CODES[topic]
            for item in catalog.with_subsections(sections, section.position)
        }
        texts, left_out = _fit(list(on_topic.values()), MAX_CHARACTERS // len(set_ids))
        source = await describe_source(session, found)
        labels.append(LabelSection(source=source, sections=texts, not_included=left_out))
    return LabelComparison(topic=topic, labels=labels)


def _fit(
    sections: Sequence[Section], room: int, start: int = 0
) -> tuple[list[SectionText], list[int]]:
    """Take sections until the room runs out. The last one may be cut, and says so."""
    texts: list[SectionText] = []
    left_out: list[int] = []
    for section in sections:
        if room <= 0:
            left_out.append(section.position)
            continue
        end = min(len(section.text), start + room)
        texts.append(
            SectionText(
                position=section.position,
                number=section.number,
                title=section.title,
                text=section.text[start:end],
                start_offset=start,
                end_offset=end,
                is_complete=end == len(section.text),
            )
        )
        room -= end - start
        start = 0
    return texts, left_out


async def history(session: AsyncSession, set_id: UUID) -> LabelHistory:
    versions = await catalog.list_versions(session, set_id)
    if not versions:
        raise NotStoredError("No such label here. Use search_medications to find labels.")
    return LabelHistory(
        set_id=set_id,
        versions=[
            VersionItem(
                source_id=source_id(set_id, version.version),
                version=version.version,
                effective_date=version.effective_date,
                retrieved_at=version.retrieved_at,
                source_url=version.source_url,
            )
            for version in versions
        ],
    )


async def check_quote(
    session: AsyncSession, set_id: UUID, version: int, quote: str, position: int | None
) -> CitationCheck:
    found = await find_version(session, set_id, version)
    sections = await catalog.list_sections(session, found)
    if position is not None:
        sections = [section for section in sections if section.position == position]
        if not sections:
            raise NotStoredError("No such section. Use get_drug_label to see the sections.")
    locations = [
        QuoteLocation(
            section_position=section.position,
            section_title=section.title,
            start_offset=span[0],
            end_offset=span[1],
            text=section.text[slice(*span)],
        )
        for section in sections
        if (span := find_quote(quote, section.text))
    ]
    return CitationCheck(
        found=bool(locations),
        source=await describe_source(session, found),
        locations=locations[:MAX_LOCATIONS],
    )
