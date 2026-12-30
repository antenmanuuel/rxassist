import asyncio
import io
import zipfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import selectinload, undefer

from rxassist_core.cli import read_set_ids
from rxassist_core.ingestion import LabelIngestor, Status
from rxassist_core.models import (
    IngestionAttempt,
    Label,
    LabelVersion,
    Medication,
    Product,
    ProductMedication,
    Section,
)
from rxassist_core.sources.dailymed import DailyMed
from rxassist_core.sources.http import SourceClient
from rxassist_core.sources.rxnorm import RxNorm

SET_ID = UUID("11111111-2222-3333-4444-555555555555")
MISSING_SET_ID = UUID("99999999-2222-3333-4444-555555555555")
VERSION_3 = (Path(__file__).parent / "fixtures" / "example_label.xml").read_bytes()
INGREDIENTS = {"UNII000001": ("101", "examplamine"), "UNII000002": ("102", "testazide")}


def as_version(number: int) -> bytes:
    return VERSION_3.replace(b'<versionNumber value="3"/>', b'<versionNumber value="%d"/>' % number)


class FakeSources:
    """Answers like DailyMed and RxNorm. Tests change what is published."""

    def __init__(self) -> None:
        self.versions = {3: VERSION_3}
        self.brand = "Examplex"
        # The salt is unknown to RxNorm at first, so its moiety is used.
        self.ingredients = dict(INGREDIENTS)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, params = request.url.path, request.url.params
        if str(MISSING_SET_ID) in path:
            return httpx.Response(404)
        if path.endswith("/history.json"):
            history = [{"spl_version": number} for number in self.versions]
            return httpx.Response(200, json={"data": {"history": history}})
        if path.endswith(f"/spls/{SET_ID}.xml"):
            return httpx.Response(200, content=self.versions[max(self.versions)])
        if path.endswith("/getFile.cfm"):
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as files:
                files.writestr("label.xml", self.versions[int(params["version"])])
            return httpx.Response(200, content=archive.getvalue())
        if path.endswith("/rxcui.json"):
            known = self.ingredients.get(params["id"])
            return httpx.Response(200, json={"idGroup": {"rxnormId": [known[0]] if known else []}})
        rxcui = path.split("/")[-2]
        name = dict(self.ingredients.values())[rxcui]
        concept = {"rxcui": rxcui, "name": name, "tty": params["tty"]}
        if params["tty"] == "SBD":
            concept["name"] = f"{name} 5 MG Oral Tablet [{self.brand}]"
        return httpx.Response(
            200, json={"relatedGroup": {"conceptGroup": [{"conceptProperties": [concept]}]}}
        )


@pytest.fixture
def sources() -> FakeSources:
    return FakeSources()


def run[T](
    database: str,
    sources: FakeSources,
    use: Callable[[LabelIngestor, AsyncSession], Awaitable[T]],
) -> T:
    async def main() -> T:
        engine = create_async_engine(database)
        transport = httpx.MockTransport(sources)
        async with (
            httpx.AsyncClient(transport=transport) as client,
            AsyncSession(engine) as session,
        ):
            http = SourceClient(client, min_interval=0)
            result = await use(LabelIngestor(engine, DailyMed(http), RxNorm(http)), session)
        await engine.dispose()
        return result

    return asyncio.run(main())


async def count(session: AsyncSession, model: type) -> int:
    return await session.scalar(select(func.count()).select_from(model)) or 0


@pytest.mark.integration
def test_a_label_is_stored_with_its_source_products_and_sections(
    database: str, sources: FakeSources
) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> LabelVersion:
        await ingestor.ingest_version(SET_ID)
        return (
            await session.scalars(
                select(LabelVersion).options(
                    undefer(LabelVersion.source_xml),
                    selectinload(LabelVersion.sections),
                    selectinload(LabelVersion.products).selectinload(Product.medications),
                )
            )
        ).one()

    version = run(database, sources, use)

    assert version.source_xml == VERSION_3
    assert version.source_url.endswith(f"setid={SET_ID}&version=3")
    assert [section.number for section in version.sections] == ["4", "16", "16.1", "16.2", None]
    tablet, solution = version.products
    assert {medication.name for medication in tablet.medications} == {"examplamine", "testazide"}
    assert [medication.name for medication in solution.medications] == ["examplamine"]


@pytest.mark.integration
def test_loading_the_same_version_again_changes_nothing(
    database: str, sources: FakeSources
) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> tuple[list[Status], list[int]]:
        statuses = [(await ingestor.ingest_version(SET_ID)).status for _ in range(2)]
        models = (LabelVersion, Product, Section, Medication, IngestionAttempt)
        return statuses, [await count(session, model) for model in models]

    assert run(database, sources, use) == (["stored", "unchanged"], [1, 2, 5, 2, 2])


@pytest.mark.integration
def test_parallel_loads_store_a_version_once(database: str, sources: FakeSources) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> tuple[list[str], int]:
        results = await asyncio.gather(*[ingestor.ingest_version(SET_ID) for _ in range(5)])
        return sorted(result.status for result in results), await count(session, LabelVersion)

    assert run(database, sources, use) == (["stored"] + ["unchanged"] * 4, 1)


@pytest.mark.integration
def test_older_versions_are_kept_beside_the_current_one(
    database: str, sources: FakeSources
) -> None:
    sources.versions |= {number: as_version(number) for number in (1, 2, 5)}

    async def use(ingestor: LabelIngestor, session: AsyncSession) -> tuple[list[int | None], int]:
        results = await ingestor.ingest_label(SET_ID, previous=2)
        return [result.version for result in results], await count(session, Label)

    assert run(database, sources, use) == ([5, 3, 2], 1)


@pytest.mark.integration
def test_a_stored_version_is_never_replaced(database: str, sources: FakeSources) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> tuple[str | None, bytes]:
        await ingestor.ingest_version(SET_ID)
        sources.versions[3] = VERSION_3.replace(b"below 30", b"below 45")
        changed = await ingestor.ingest_version(SET_ID)
        stored = (await session.scalars(select(LabelVersion.source_xml))).one()
        return changed.error, stored

    error, stored = run(database, sources, use)
    assert error == "Version 3 is already stored with different content"
    assert stored == VERSION_3


@pytest.mark.integration
def test_failures_are_recorded_and_store_nothing(database: str, sources: FakeSources) -> None:
    async def use(
        ingestor: LabelIngestor, session: AsyncSession
    ) -> tuple[list[IngestionAttempt], int]:
        await ingestor.ingest_version(MISSING_SET_ID)
        sources.versions = {3: as_version(4)}
        await ingestor.ingest_version(SET_ID, 3)
        sources.versions = {3: b"<html>maintenance</html>"}
        await ingestor.ingest_version(SET_ID)
        attempts = await session.scalars(select(IngestionAttempt).order_by(IngestionAttempt.id))
        return list(attempts), await count(session, Label)

    attempts, labels = run(database, sources, use)

    assert [attempt.status for attempt in attempts] == ["failed"] * 3
    missing, wrong_version, not_a_label = [attempt.error or "" for attempt in attempts]
    assert missing.startswith("Not found")
    assert "version 4 instead" in wrong_version
    assert not_a_label == "Not an SPL document"
    assert labels == 0


@pytest.mark.integration
def test_migrations_match_the_models(database: str, alembic_config: Config) -> None:
    command.check(alembic_config)


def test_seed_file_allows_comments_and_repeats(tmp_path: Path) -> None:
    file = tmp_path / "labels.txt"
    file.write_text(f"# examples\n\n{SET_ID}  # one\n{SET_ID}\n{MISSING_SET_ID}\n")
    assert read_set_ids(file) == [SET_ID, MISSING_SET_ID]


@pytest.mark.integration
def test_brand_names_are_refreshed_without_a_new_label(database: str, sources: FakeSources) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> set[str]:
        await ingestor.ingest_version(SET_ID)
        found = await session.scalars(select(Medication.brand_names))
        return {brand for brands in found for brand in brands}

    assert run(database, sources, use) == {"Examplex"}
    sources.brand = "Newbrand"
    assert run(database, sources, use) == {"Newbrand"}


@pytest.mark.integration
def test_the_listed_substance_wins_over_its_moiety_also_for_a_stored_label(
    database: str, sources: FakeSources
) -> None:
    async def use(ingestor: LabelIngestor, session: AsyncSession) -> list[set[str]]:
        await ingestor.ingest_version(SET_ID)
        products = await session.scalars(
            select(Product).order_by(Product.position).options(selectinload(Product.medications))
        )
        return [{medication.name for medication in product.medications} for product in products]

    assert run(database, sources, use) == [{"examplamine", "testazide"}, {"examplamine"}]
    sources.ingredients["SALT000001"] = ("103", "examplamine salt")
    assert run(database, sources, use) == [{"examplamine salt", "testazide"}, {"examplamine"}]


@pytest.mark.integration
@pytest.mark.parametrize("parser_change", ["finds more products", "finds fewer products"])
def test_a_stored_label_that_the_parser_reads_differently_is_reported(
    database: str, sources: FakeSources, parser_change: str
) -> None:
    async def use(
        ingestor: LabelIngestor, session: AsyncSession
    ) -> tuple[str, str | None, list[str], list[str]]:
        await ingestor.ingest_version(SET_ID)
        first, second = (await session.scalars(select(Product).order_by(Product.position))).all()
        if parser_change == "finds more products":
            await session.execute(
                delete(ProductMedication).where(ProductMedication.product_id == second.id)
            )
            await session.execute(delete(Product).where(Product.id == second.id))
        else:
            session.add(
                Product(
                    label_version_id=first.label_version_id, position=3, name="Extra", routes=[]
                )
            )
        await session.commit()
        names = select(Product.name).order_by(Product.position)
        before = list(await session.scalars(names))
        await session.commit()
        result = await ingestor.ingest_version(SET_ID)
        return result.status, result.error, before, list(await session.scalars(names))

    status, error, before, after = run(database, sources, use)
    assert status == "failed"
    assert "rxassist-reparse" in (error or "")
    assert after == before
