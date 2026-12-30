"""Load labels from DailyMed into the database. Safe to repeat and to run in parallel."""

import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from rxassist_core.models import (
    Chunk,
    IngestionAttempt,
    Label,
    LabelVersion,
    Medication,
    Product,
    Section,
)
from rxassist_core.sources.dailymed import DailyMed, label_url
from rxassist_core.sources.http import SourceError
from rxassist_core.sources.rxnorm import Ingredient, RxNorm
from rxassist_core.sources.spl import (
    ActiveIngredient,
    ParsedLabel,
    ParsedProduct,
    SplParseError,
    parse_label,
)

logger = logging.getLogger(__name__)

Status = Literal["stored", "unchanged", "failed"]
type Ingredients = dict[ActiveIngredient, list[Ingredient]]
type Medications = dict[ActiveIngredient, list[Medication]]


class LabelConflictError(Exception):
    """The document does not match what was requested or what is already stored."""


@dataclass(frozen=True)
class IngestionResult:
    set_id: UUID
    version: int | None
    status: Status
    error: str | None = None


class LabelIngestor:
    def __init__(self, engine: AsyncEngine, dailymed: DailyMed, rxnorm: RxNorm) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._dailymed = dailymed
        self._rxnorm = rxnorm

    async def ingest_label(self, set_id: UUID, *, previous: int = 0) -> list[IngestionResult]:
        """Load the current version of a label and up to `previous` older ones."""
        current = await self.ingest_version(set_id)
        results = [current]
        if previous == 0 or current.version is None:
            return results
        try:
            versions = await self._dailymed.versions(set_id)
        except SourceError as error:
            return [*results, await self._record_failure(set_id, None, error)]
        older = [version for version in versions if version < current.version]
        for version in older[:previous]:
            results.append(await self.ingest_version(set_id, version))
        return results

    async def ingest_version(self, set_id: UUID, version: int | None = None) -> IngestionResult:
        """Load one version, or the current one. Expected failures are recorded, not raised."""
        try:
            if version is None:
                xml = await self._dailymed.current_label(set_id)
            else:
                xml = await self._dailymed.label_version(set_id, version)
            label = parse_label(xml)
            if label.set_id != set_id or version not in (None, label.version):
                raise LabelConflictError(
                    f"Received label {label.set_id} version {label.version} instead"
                )
            # Look everything up before opening a transaction, so that a slow service
            # never holds database locks.
            ingredients = await find_ingredients(self._rxnorm, label)
            return await self._store(label, xml, ingredients)
        except (SourceError, SplParseError, LabelConflictError) as error:
            return await self._record_failure(set_id, version, error)

    async def _store(
        self, label: ParsedLabel, xml: bytes, ingredients: Ingredients
    ) -> IngestionResult:
        content_hash = hashlib.sha256(xml).hexdigest()
        async with self._sessions.begin() as session:
            label_id = await _lock_label(session, label.set_id)
            stored_hash = await session.scalar(
                select(LabelVersion.content_hash).filter_by(
                    label_id=label_id, version=label.version
                )
            )
            if stored_hash not in (None, content_hash):
                raise LabelConflictError(
                    f"Version {label.version} is already stored with different content"
                )
            status: Status = "unchanged" if stored_hash else "stored"
            # RxNorm changes, so what comes from it is refreshed even when the label is the same.
            medications = await save_medications(session, ingredients)
            if status == "stored":
                session.add(_build_version(label, label_id, xml, content_hash, medications))
            else:
                await _refresh_medications(session, label, label_id, medications)
            session.add(IngestionAttempt(set_id=label.set_id, version=label.version, status=status))
        return IngestionResult(label.set_id, label.version, status)

    async def _record_failure(
        self, set_id: UUID, version: int | None, error: Exception
    ) -> IngestionResult:
        async with self._sessions.begin() as session:
            session.add(
                IngestionAttempt(set_id=set_id, version=version, status="failed", error=str(error))
            )
        return IngestionResult(set_id, version, "failed", str(error))


async def find_ingredients(rxnorm: RxNorm, label: ParsedLabel) -> Ingredients:
    """Map each active ingredient on the label to RxNorm.

    The substance comes first, because its moiety can have a name that nobody uses:
    the moiety of bisacodyl is deacetylbisacodyl.
    """
    found: Ingredients = {}
    for active in {item for product in label.products for item in product.active_ingredients}:
        substance = active.unii and await rxnorm.ingredient_for_unii(active.unii)
        if substance:
            found[active] = [substance]
            continue
        moieties = [await rxnorm.ingredient_for_unii(unii) for unii in active.moiety_uniis]
        found[active] = [moiety for moiety in moieties if moiety]
        if not found[active]:
            logger.warning("RxNorm has no single ingredient for %s", active)
    return found


async def _lock_label(session: AsyncSession, set_id: UUID) -> int:
    """Create the label if needed, and make other loads of it wait for this one."""
    await session.execute(insert(Label).values(set_id=set_id).on_conflict_do_nothing())
    return (
        await session.scalars(select(Label.id).filter_by(set_id=set_id).with_for_update())
    ).one()


async def save_medications(session: AsyncSession, ingredients: Ingredients) -> Medications:
    """Return the medications for each active ingredient, creating missing ones."""
    by_code = {item.rxcui: item for found in ingredients.values() for item in found}
    if not by_code:
        return {}
    # A fixed order keeps parallel loads from deadlocking on the same medications.
    rows = [
        {"rxcui": rxcui, "name": found.name, "brand_names": list(found.brand_names)}
        for rxcui, found in sorted(by_code.items())
    ]
    new = insert(Medication).values(rows)
    await session.execute(
        new.on_conflict_do_update(
            index_elements=[Medication.rxcui], set_={"brand_names": new.excluded.brand_names}
        )
    )
    saved = await session.scalars(select(Medication).where(Medication.rxcui.in_(by_code)))
    by_rxcui = {medication.rxcui: medication for medication in saved}
    return {
        active: [by_rxcui[item.rxcui] for item in found] for active, found in ingredients.items()
    }


async def _refresh_medications(
    session: AsyncSession, label: ParsedLabel, label_id: int, medications: Medications
) -> None:
    stored = await session.scalars(
        select(Product)
        .join(LabelVersion, LabelVersion.id == Product.label_version_id)
        .where(LabelVersion.label_id == label_id, LabelVersion.version == label.version)
        .options(selectinload(Product.medications))
    )
    by_position = {product.position: product for product in stored}
    if len(by_position) != len(label.products):
        # The document is the same, so the parser was fixed after this version was stored.
        raise LabelConflictError(
            f"Version {label.version} is stored with {len(by_position)} products, but the parser "
            f"now finds {len(label.products)}. Run rxassist-reparse"
        )
    changed = False
    for position, product in enumerate(label.products, start=1):
        found = _medications_in(product, medications)
        changed |= set(found) != set(by_position[position].medications)
        by_position[position].medications = found
    if changed:
        # Passages are indexed with these names, so they must be indexed again.
        sections = (
            select(Section.id)
            .join(LabelVersion, LabelVersion.id == Section.label_version_id)
            .where(LabelVersion.label_id == label_id, LabelVersion.version == label.version)
        )
        await session.execute(delete(Chunk).where(Chunk.section_id.in_(sections)))


def _medications_in(product: ParsedProduct, medications: Medications) -> list[Medication]:
    found = [item for active in product.active_ingredients for item in medications.get(active, [])]
    return list({medication.id: medication for medication in found}.values())


def _build_version(
    label: ParsedLabel,
    label_id: int,
    xml: bytes,
    content_hash: str,
    medications: Medications,
) -> LabelVersion:
    return LabelVersion(
        label_id=label_id,
        version=label.version,
        category=label.category,
        title=label.title,
        manufacturer=label.manufacturer,
        effective_date=label.effective_date,
        source_url=label_url(label.set_id, label.version),
        source_xml=xml,
        content_hash=content_hash,
        retrieved_at=datetime.now(UTC),
        products=build_products(label, medications),
        sections=build_sections(label),
    )


def build_products(label: ParsedLabel, medications: Medications) -> list[Product]:
    return [
        Product(
            position=position,
            ndc=product.ndc,
            name=product.name,
            generic_name=product.generic_name,
            dosage_form=product.dosage_form,
            strength=product.strength,
            routes=list(product.routes),
            medications=_medications_in(product, medications),
        )
        for position, product in enumerate(label.products, start=1)
    ]


def build_sections(label: ParsedLabel) -> list[Section]:
    return [
        Section(
            position=section.position,
            parent_position=section.parent_position,
            depth=section.depth,
            loinc_code=section.loinc_code,
            number=section.number,
            title=section.title,
            text=section.text,
        )
        for section in label.sections
    ]
