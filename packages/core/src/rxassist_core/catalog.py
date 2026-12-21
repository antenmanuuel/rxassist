"""Read stored medications and labels."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ScalarSelect, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, contains_eager, selectinload

from rxassist_core.models import Label, LabelVersion, Medication, Product, Section


@dataclass(frozen=True)
class MedicationSummary:
    rxcui: str
    name: str
    label_count: int


@dataclass(frozen=True)
class MedicationPage:
    items: list[MedicationSummary]
    total: int


@dataclass(frozen=True)
class NamedLabel:
    """One ingredient of one product that a label covers."""

    label_id: int
    medication: str
    product: str


def current_version() -> ScalarSelect[int]:
    """The highest stored version number of the label in the outer query."""
    other = aliased(LabelVersion)
    return (
        select(func.max(other.version))
        .where(other.label_id == LabelVersion.label_id)
        .scalar_subquery()
    )


async def search_medications(
    session: AsyncSession, search: str | None, *, limit: int, offset: int
) -> MedicationPage:
    """List medications with a current label, optionally by ingredient or product name."""
    matching = (
        select(Medication.rxcui, Medication.name, LabelVersion.label_id)
        .select_from(LabelVersion)
        .join(LabelVersion.products)
        .join(Product.medications)
        .where(LabelVersion.version == current_version())
    )
    if search:
        matching = matching.where(
            or_(
                Medication.name.icontains(search, autoescape=True),
                Product.name.icontains(search, autoescape=True),
            )
        )
    rows = matching.subquery()
    grouped = select(
        rows.c.rxcui, rows.c.name, func.count(rows.c.label_id.distinct()).label("label_count")
    ).group_by(rows.c.rxcui, rows.c.name)

    total = await session.scalar(select(func.count()).select_from(grouped.subquery())) or 0
    # The code breaks ties, so that pages never repeat or skip a medication.
    page = await session.execute(
        grouped.order_by(rows.c.name, rows.c.rxcui).limit(limit).offset(offset)
    )
    return MedicationPage([MedicationSummary(*row) for row in page], total)


async def get_medication(session: AsyncSession, rxcui: str) -> Medication | None:
    return (await session.scalars(select(Medication).filter_by(rxcui=rxcui))).one_or_none()


async def current_labels(session: AsyncSession, medication: Medication) -> Sequence[LabelVersion]:
    """The current version of each label that has a product with this medication."""
    return (
        await session.scalars(
            select(LabelVersion)
            .join(LabelVersion.label)
            .options(contains_eager(LabelVersion.label), selectinload(LabelVersion.products))
            .where(
                LabelVersion.version == current_version(),
                LabelVersion.products.any(Product.medications.any(Medication.id == medication.id)),
            )
            .order_by(LabelVersion.title, LabelVersion.manufacturer, LabelVersion.id)
        )
    ).all()


async def get_label_version(
    session: AsyncSession, set_id: UUID, version: int | None = None
) -> LabelVersion | None:
    """One version of a label, or its current version."""
    query = (
        select(LabelVersion)
        .join(LabelVersion.label)
        .options(contains_eager(LabelVersion.label), selectinload(LabelVersion.products))
        .where(Label.set_id == set_id)
        .order_by(LabelVersion.version.desc())
        .limit(1)
    )
    if version is not None:
        query = query.where(LabelVersion.version == version)
    return (await session.scalars(query)).one_or_none()


async def list_versions(session: AsyncSession, set_id: UUID) -> Sequence[LabelVersion]:
    """Stored versions of a label, newest first."""
    return (
        await session.scalars(
            select(LabelVersion)
            .join(LabelVersion.label)
            .where(Label.set_id == set_id)
            .order_by(LabelVersion.version.desc())
        )
    ).all()


async def list_sections(session: AsyncSession, version: LabelVersion) -> Sequence[Section]:
    return (
        await session.scalars(
            select(Section).filter_by(label_version_id=version.id).order_by(Section.position)
        )
    ).all()


async def named_labels(session: AsyncSession) -> list[NamedLabel]:
    """List the names under which each current label can be found."""
    rows = await session.execute(
        select(LabelVersion.label_id, Medication.name.label("medication"), Product.name)
        .join(Product, Product.label_version_id == LabelVersion.id)
        .join(Product.medications)
        .where(LabelVersion.version == current_version())
        .distinct()
    )
    return [NamedLabel(row.label_id, row.medication, row.name) for row in rows]


def with_subsections(sections: Sequence[Section], position: int) -> list[Section]:
    """A section and everything below it, in document order. Empty if it does not exist."""
    inside: set[int] = set()
    found = []
    for section in sections:
        if section.position == position or section.parent_position in inside:
            inside.add(section.position)
            found.append(section)
    return found
