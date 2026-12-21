"""Load labels from DailyMed into the database. Safe to repeat and to run in parallel."""

import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from rxassist_core.models import (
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
from rxassist_core.sources.spl import ParsedLabel, SplParseError, parse_label

logger = logging.getLogger(__name__)

Status = Literal["stored", "unchanged", "failed"]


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
            ingredients = await self._find_ingredients(label)
            return await self._store(label, xml, ingredients)
        except (SourceError, SplParseError, LabelConflictError) as error:
            return await self._record_failure(set_id, version, error)

    async def _find_ingredients(self, label: ParsedLabel) -> dict[str, Ingredient]:
        """Map each substance code on the label to its ingredient."""
        found = {}
        for moiety in {item for product in label.products for item in product.active_moieties}:
            ingredient = await self._rxnorm.ingredient_for_unii(moiety.unii)
            if ingredient is None:
                logger.warning("RxNorm has no single ingredient for %s", moiety)
            else:
                found[moiety.unii] = ingredient
        return found

    async def _store(
        self, label: ParsedLabel, xml: bytes, ingredients: dict[str, Ingredient]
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
            if status == "stored":
                medications = await _save_medications(session, ingredients)
                session.add(_build_version(label, label_id, xml, content_hash, medications))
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


async def _lock_label(session: AsyncSession, set_id: UUID) -> int:
    """Create the label if needed, and make other loads of it wait for this one."""
    await session.execute(insert(Label).values(set_id=set_id).on_conflict_do_nothing())
    return (
        await session.scalars(select(Label.id).filter_by(set_id=set_id).with_for_update())
    ).one()


async def _save_medications(
    session: AsyncSession, ingredients: dict[str, Ingredient]
) -> dict[str, Medication]:
    """Return the medication for each substance code, creating missing ones."""
    names = {ingredient.rxcui: ingredient.name for ingredient in ingredients.values()}
    if not names:
        return {}
    # A fixed order keeps parallel loads from deadlocking on the same medications.
    rows = [{"rxcui": rxcui, "name": names[rxcui]} for rxcui in sorted(names)]
    await session.execute(insert(Medication).values(rows).on_conflict_do_nothing())
    saved = await session.scalars(select(Medication).where(Medication.rxcui.in_(names)))
    by_rxcui = {medication.rxcui: medication for medication in saved}
    return {unii: by_rxcui[ingredient.rxcui] for unii, ingredient in ingredients.items()}


def _build_version(
    label: ParsedLabel,
    label_id: int,
    xml: bytes,
    content_hash: str,
    medications: dict[str, Medication],
) -> LabelVersion:
    return LabelVersion(
        label_id=label_id,
        version=label.version,
        title=label.title,
        manufacturer=label.manufacturer,
        effective_date=label.effective_date,
        source_url=label_url(label.set_id, label.version),
        source_xml=xml,
        content_hash=content_hash,
        retrieved_at=datetime.now(UTC),
        products=[
            Product(
                position=position,
                ndc=product.ndc,
                name=product.name,
                generic_name=product.generic_name,
                dosage_form=product.dosage_form,
                strength=product.strength,
                routes=list(product.routes),
                medications=list(
                    {
                        medication.id: medication
                        for moiety in product.active_moieties
                        if (medication := medications.get(moiety.unii))
                    }.values()
                ),
            )
            for position, product in enumerate(label.products, start=1)
        ],
        sections=[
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
        ],
    )
