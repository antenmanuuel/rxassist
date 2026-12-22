"""Two small labels for search tests, and an embedder that needs no model."""

import hashlib
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.config import Settings
from rxassist_core.models import Label, LabelCategory, LabelVersion, Medication, Product, Section
from rxassist_core.retrieval.embedding import EMBEDDING_DIMENSIONS
from rxassist_core.retrieval.indexing import index_labels

FIRST, SECOND = UUID(int=1), UUID(int=2)


class WordEmbedder:
    """Texts are similar when they share words. Needs no model and always agrees."""

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        vector = [0.01] * EMBEDDING_DIMENSIONS
        for word in text.lower().split():
            digest = hashlib.sha256(word.strip(".,:?()").encode()).digest()
            vector[int.from_bytes(digest[:4]) % EMBEDDING_DIMENSIONS] += 1
        return vector


def label(
    set_id: UUID, number: int, name: str, sections: list[Section], row: Label
) -> LabelVersion:
    return LabelVersion(
        label=row,
        version=number,
        category=LabelCategory.PRESCRIPTION,
        title=name,
        manufacturer="Example Labs",
        effective_date=date(2026, 1, 1),
        source_url="https://example.test",
        source_xml=b"<document/>",
        content_hash="0" * 64,
        retrieved_at=datetime(2026, 1, 1, tzinfo=UTC),
        products=[
            Product(
                position=1,
                name=name,
                routes=[],
                medications=[
                    Medication(rxcui=f"{set_id.int}{number}", name=f"{name}ine", brand_names=[name])
                ],
            )
        ],
        sections=sections,
    )


async def add_labels(engine: AsyncEngine) -> None:
    first, second = Label(set_id=FIRST), Label(set_id=SECOND)
    async with AsyncSession(engine) as session, session.begin():
        session.add_all(
            [
                label(
                    FIRST,
                    1,
                    "Alpha",
                    [Section(position=1, depth=0, text="Old rash advice")],
                    first,
                ),
                label(
                    FIRST,
                    2,
                    "Alpha",
                    [
                        Section(position=1, depth=0, number="5", title="WARNINGS", text=""),
                        Section(
                            position=2,
                            parent_position=1,
                            depth=1,
                            text="May cause a rash.\n" + "Rash can spread. " * 200,
                        ),
                        Section(position=3, depth=0, title="STORAGE", text="Keep it dry."),
                    ],
                    first,
                ),
                label(
                    SECOND,
                    1,
                    "Beta",
                    [Section(position=1, depth=0, text="A rash is rare.")],
                    second,
                ),
            ]
        )


async def add_indexed_labels(engine: AsyncEngine) -> None:
    await add_labels(engine)
    await index_labels(engine, WordEmbedder(), Settings())
