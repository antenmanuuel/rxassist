"""Read stored labels again after the parser was fixed: `rxassist-reparse`

The original document of every version is stored, so DailyMed is not asked again. Only
differences are reported, unless --apply is given, because citations point at this text.
"""

import argparse
import asyncio
import hashlib
import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import joinedload, selectinload, undefer

from rxassist_core.cli import REQUEST_TIMEOUT_SECONDS
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.ingestion import (
    Ingredients,
    build_products,
    build_sections,
    find_ingredients,
    save_medications,
)
from rxassist_core.models import Chunk, LabelVersion, Product, ProductMedication, Section
from rxassist_core.sources import rxnorm
from rxassist_core.sources.http import SourceClient, SourceError
from rxassist_core.sources.spl import ParsedLabel, SplParseError, parse_label

VERSION_FIELDS = ("category", "title", "manufacturer", "effective_date")
PRODUCT_FIELDS = (
    "position",
    "ndc",
    "name",
    "generic_name",
    "dosage_form",
    "strength",
    "routes",
)
SECTION_FIELDS = (
    "position",
    "parent_position",
    "depth",
    "loinc_code",
    "number",
    "title",
    "text",
)

Status = Literal["same", "different", "updated", "failed"]


class SourceChangedError(Exception):
    """The stored document is not the one that was downloaded."""


@dataclass(frozen=True)
class ReparseResult:
    set_id: UUID
    version: int
    status: Status
    detail: str = ""


async def reparse_labels(
    engine: AsyncEngine, client: rxnorm.RxNorm, *, apply: bool = False
) -> AsyncIterator[ReparseResult]:
    """Compare each stored version with what the parser reads now, and update it if asked."""
    async with AsyncSession(engine) as session:
        ids = (await session.scalars(select(LabelVersion.id).order_by(LabelVersion.id))).all()
    for version_id in ids:
        yield await _reparse(engine, client, version_id, apply)


async def _reparse(
    engine: AsyncEngine, client: rxnorm.RxNorm, version_id: int, apply: bool
) -> ReparseResult:
    async with AsyncSession(engine) as session:
        stored = (
            await session.scalars(
                select(LabelVersion)
                .where(LabelVersion.id == version_id)
                .options(
                    undefer(LabelVersion.source_xml),
                    joinedload(LabelVersion.label),
                    selectinload(LabelVersion.products),
                    selectinload(LabelVersion.sections),
                )
            )
        ).one()
    set_id, version = stored.label.set_id, stored.version
    try:
        label = _read_source(stored)
        differences = _differences(stored, label)
        if not differences:
            return ReparseResult(set_id, version, "same")
        if apply:
            # Before the transaction, so that a slow service never holds database locks.
            ingredients = await find_ingredients(client, label)
            await _replace(engine, version_id, label, ingredients)
    except (SourceChangedError, SplParseError, SourceError) as error:
        return ReparseResult(set_id, version, "failed", str(error))
    return ReparseResult(
        set_id, version, "updated" if apply else "different", ", ".join(differences)
    )


def _read_source(stored: LabelVersion) -> ParsedLabel:
    if hashlib.sha256(stored.source_xml).hexdigest() != stored.content_hash:
        raise SourceChangedError("The stored document does not match its checksum")
    label = parse_label(stored.source_xml)
    if (label.set_id, label.version) != (stored.label.set_id, stored.version):
        raise SourceChangedError(
            f"The stored document is label {label.set_id} version {label.version}"
        )
    return label


def _differences(stored: LabelVersion, label: ParsedLabel) -> list[str]:
    found = [name for name in VERSION_FIELDS if getattr(stored, name) != getattr(label, name)]
    for name, fields, before, after in (
        ("products", PRODUCT_FIELDS, stored.products, build_products(label, {})),
        ("sections", SECTION_FIELDS, stored.sections, build_sections(label)),
    ):
        old, new = _rows(before, fields), _rows(after, fields)
        changed = sum(old.get(position) != new.get(position) for position in old | new)
        if changed:
            found.append(f"{name}: {changed} changed ({len(old)} before, {len(new)} now)")
    return found


def _rows(
    items: Sequence[Product] | Sequence[Section], fields: tuple[str, ...]
) -> dict[int, list[object]]:
    return {item.position: [getattr(item, field) for field in fields] for item in items}


async def _replace(
    engine: AsyncEngine, version_id: int, label: ParsedLabel, ingredients: Ingredients
) -> None:
    """Replace everything that comes from the parser, in one transaction."""
    async with AsyncSession(engine) as session, session.begin():
        # The indexer takes the same lock, so neither works with half of the other's rows.
        version = (
            await session.scalars(
                select(LabelVersion).where(LabelVersion.id == version_id).with_for_update()
            )
        ).one()
        medications = await save_medications(session, ingredients)
        sections = select(Section.id).filter_by(label_version_id=version_id)
        products = select(Product.id).filter_by(label_version_id=version_id)
        await session.execute(delete(Chunk).where(Chunk.section_id.in_(sections)))
        await session.execute(delete(Section).filter_by(label_version_id=version_id))
        await session.execute(
            delete(ProductMedication).where(ProductMedication.product_id.in_(products))
        )
        await session.execute(delete(Product).filter_by(label_version_id=version_id))
        for name in VERSION_FIELDS:
            setattr(version, name, getattr(label, name))
        for product in build_products(label, medications):
            product.label_version_id = version_id
            session.add(product)
        for section in build_sections(label):
            section.label_version_id = version_id
            session.add(section)


async def _run(apply: bool) -> bool:
    """Print every version that is not the same. Returns whether all could be read."""
    engine = create_engine(get_settings())
    counts: dict[Status, int] = {"same": 0, "different": 0, "updated": 0, "failed": 0}
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as http:
            client = rxnorm.RxNorm(SourceClient(http, min_interval=rxnorm.MIN_INTERVAL_SECONDS))
            async for result in reparse_labels(engine, client, apply=apply):
                counts[result.status] += 1
                if result.status != "same":
                    print(result.set_id, f"v{result.version}", result.status, result.detail)
    finally:
        await engine.dispose()
    print(", ".join(f"{number} {status}" for status, number in counts.items() if number))
    if counts["different"]:
        print("Nothing was changed. Use --apply to store what the parser reads now")
    if counts["updated"]:
        print("Run rxassist-index now. Until then, search does not find the updated labels")
    return not counts["failed"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare stored labels with what the parser reads from them now."
    )
    parser.add_argument(
        "--apply", action="store_true", help="store the differences instead of only listing them"
    )
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    if not asyncio.run(_run(arguments.apply)):
        raise SystemExit(1)
