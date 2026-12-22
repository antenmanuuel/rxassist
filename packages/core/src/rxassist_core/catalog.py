"""Read stored medications and labels."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ScalarSelect, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, contains_eager, selectinload

from rxassist_core.facets import FormGroup, ProductKind, company, form_group, product_kind
from rxassist_core.models import Label, LabelCategory, LabelVersion, Medication, Product, Section

MAX_BRANDS = 3


@dataclass(frozen=True)
class MedicationSummary:
    rxcui: str
    name: str
    label_count: int
    categories: list[LabelCategory]
    brands: list[str]


@dataclass(frozen=True)
class MedicationPage:
    items: list[MedicationSummary]
    total: int


@dataclass(frozen=True)
class CompanyCount:
    name: str
    label_count: int


@dataclass(frozen=True)
class NamedLabel:
    """One ingredient of one product that a label covers."""

    label_id: int
    medication: str
    product: str
    brand_names: Sequence[str] = ()


def current_version() -> ScalarSelect[int]:
    """The highest stored version number of the label in the outer query."""
    other = aliased(LabelVersion)
    return (
        select(func.max(other.version))
        .where(other.label_id == LabelVersion.label_id)
        .scalar_subquery()
    )


async def search_medications(
    session: AsyncSession,
    search: str | None,
    *,
    category: LabelCategory | None = None,
    kind: ProductKind | None = None,
    form: FormGroup | None = None,
    manufacturer: str | None = None,
    limit: int,
    offset: int,
) -> MedicationPage:
    """List medications with a current label, optionally by ingredient, brand or product name.

    One product has to meet every condition, and only the labels that do are counted.
    """
    matching = (
        select(
            Medication.rxcui,
            Medication.name,
            Medication.brand_names,
            LabelVersion.label_id,
            LabelVersion.category,
            Product.name.label("product"),
        )
        .select_from(LabelVersion)
        .join(LabelVersion.products)
        .join(Product.medications)
        .where(LabelVersion.version == current_version())
    )
    if category:
        matching = matching.where(LabelVersion.category == category)
    if kind:
        matching = matching.where(product_kind() == kind.value)
    if form:
        matching = matching.where(form_group() == form.value)
    if manufacturer:
        matching = matching.where(company() == manufacturer)
    if search:
        matching = matching.where(
            or_(
                Medication.name.icontains(search, autoescape=True),
                Product.name.icontains(search, autoescape=True),
                func.array_to_string(Medication.brand_names, "\n").icontains(
                    search, autoescape=True
                ),
            )
        )
    rows = matching.subquery()
    grouped = select(
        rows.c.rxcui,
        rows.c.name,
        func.count(rows.c.label_id.distinct()).label("label_count"),
        func.array_agg(rows.c.category.distinct()).label("categories"),
        rows.c.brand_names,
        func.array_agg(rows.c.product.distinct()).label("products"),
    ).group_by(rows.c.rxcui, rows.c.name, rows.c.brand_names)

    total = await session.scalar(select(func.count()).select_from(grouped.subquery())) or 0
    # The code breaks ties, so that pages never repeat or skip a medication.
    page = await session.execute(
        grouped.order_by(rows.c.name, rows.c.rxcui).limit(limit).offset(offset)
    )
    items = [
        MedicationSummary(
            row.rxcui,
            row.name,
            row.label_count,
            list(row.categories),
            familiar_brands(row.brand_names, row.products),
        )
        for row in page
    ]
    return MedicationPage(items, total)


async def list_companies(session: AsyncSession) -> list[CompanyCount]:
    """The companies behind the current labels, by name."""
    name = company().label("name")
    rows = await session.execute(
        select(name, func.count().label("label_count"))
        .where(LabelVersion.version == current_version())
        .group_by(name)
    )
    found = [CompanyCount(row.name, row.label_count) for row in rows]
    return sorted(found, key=lambda item: item.name.casefold())


def familiar_brands(brand_names: Sequence[str], products: Sequence[str]) -> list[str]:
    """A few brands to recognize an ingredient by: the ones with a label here.

    Without one, a short list still helps, such as Zoloft for sertraline. In a long list we
    cannot tell the well-known brands from the obscure ones, so none are shown.
    """
    sold = [brand for brand in brand_names if any(_contains(name, brand) for name in products)]
    if sold:
        return sold[:MAX_BRANDS]
    return list(brand_names) if len(brand_names) <= MAX_BRANDS else []


def _contains(name: str, brand: str) -> bool:
    return re.search(rf"\b{re.escape(brand)}\b", name, re.IGNORECASE) is not None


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
        select(
            LabelVersion.label_id,
            Medication.name.label("medication"),
            Product.name,
            Medication.brand_names,
        )
        .join(Product, Product.label_version_id == LabelVersion.id)
        .join(Product.medications)
        .where(LabelVersion.version == current_version())
        .distinct()
    )
    return [NamedLabel(row.label_id, row.medication, row.name, row.brand_names) for row in rows]


def with_subsections(sections: Sequence[Section], position: int) -> list[Section]:
    """A section and everything below it, in document order. Empty if it does not exist."""
    inside: set[int] = set()
    found = []
    for section in sections:
        if section.position == position or section.parent_position in inside:
            inside.add(section.position)
            found.append(section)
    return found
