"""Prepare stored labels for search. Run `rxassist-index` after loading labels."""

import argparse
import asyncio
from collections.abc import Sequence

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import selectinload

from rxassist_core.cache import Cache
from rxassist_core.config import Settings, get_settings
from rxassist_core.database import create_engine
from rxassist_core.models import Chunk, LabelVersion, Product, Section
from rxassist_core.retrieval.chunking import split_text
from rxassist_core.retrieval.embedding import BgeEmbedder, Embedder
from rxassist_core.retrieval.reranking import CrossEncoderReranker
from rxassist_core.retrieval.word_index import OpenSearchIndex, WordSearchUnavailableError


def index_version(settings: Settings) -> str:
    """Name everything that changes the stored passages or vectors."""
    return (
        f"{settings.embedding_model}@{settings.embedding_revision[:8]}"
        f"/lines-{settings.chunk_tokens}"
    )


async def index_labels(engine: AsyncEngine, embedder: Embedder, settings: Settings) -> int:
    """Index the label versions that are missing or out of date. Returns how many."""
    current = index_version(settings)
    is_indexed = exists().where(
        Section.label_version_id == LabelVersion.id,
        Chunk.section_id == Section.id,
        Chunk.index_version == current,
    )
    async with AsyncSession(engine) as session:
        pending = (
            await session.scalars(
                select(LabelVersion.id).where(~is_indexed).order_by(LabelVersion.id)
            )
        ).all()
    for version_id in pending:
        # One transaction per label version, so that search never sees half a label.
        async with AsyncSession(engine) as session, session.begin():
            await _index_version(session, version_id, embedder, settings.chunk_tokens, current)
    return len(pending)


async def _index_version(
    session: AsyncSession, version_id: int, embedder: Embedder, chunk_tokens: int, current: str
) -> None:
    version = (
        await session.scalars(
            select(LabelVersion)
            .where(LabelVersion.id == version_id)
            .options(
                selectinload(LabelVersion.sections),
                selectinload(LabelVersion.products).selectinload(Product.medications),
            )
            # A second indexer waits here, then replaces the same rows.
            .with_for_update()
        )
    ).one()

    chunks = []
    for section in version.sections:
        context = _context(version, section)
        for position, span in enumerate(
            split_text(section.text, embedder.count_tokens, chunk_tokens), start=1
        ):
            chunks.append(
                Chunk(
                    section_id=section.id,
                    position=position,
                    start_offset=span.start,
                    end_offset=span.end,
                    context=context,
                    text=section.text[span.start : span.end],
                    index_version=current,
                )
            )
    vectors = await asyncio.to_thread(
        embedder.embed_passages, [f"{chunk.context}\n{chunk.text}" for chunk in chunks]
    )
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk.embedding = vector

    section_ids = [section.id for section in version.sections]
    await session.execute(delete(Chunk).where(Chunk.section_id.in_(section_ids)))
    session.add_all(chunks)


def _context(version: LabelVersion, section: Section) -> str:
    """Name the medication and the headings above a passage.

    A passage such as "take it on an empty stomach" does not say what "it" is, and many
    subsections have no title of their own.
    """
    names = sorted({item.name for product in version.products for item in product.medications})
    headings = [
        " ".join(filter(None, [item.number, item.title]))
        for item in _ancestry(section, version.sections)
    ]
    return " > ".join([f"{version.title} ({', '.join(names)})", *filter(None, headings)])


def _ancestry(section: Section, sections: Sequence[Section]) -> list[Section]:
    by_position = {item.position: item for item in sections}
    path = [section]
    while path[0].parent_position is not None:
        path.insert(0, by_position[path[0].parent_position])
    return path


async def _run() -> None:
    settings = get_settings()
    engine = create_engine(settings)
    word_index = OpenSearchIndex(settings)
    cache = Cache(settings)
    try:
        embedder = BgeEmbedder(settings, allow_download=True)
        print(f"Indexed {await index_labels(engine, embedder, settings)} label versions")
        # The API never downloads models, so make sure that this one is here too. Before
        # OpenSearch, which is optional and stops this command if it is not running.
        await asyncio.to_thread(CrossEncoderReranker(settings, allow_download=True).load)
        print(f"Copied {await word_index.rebuild(engine)} passages to OpenSearch")
        # Results found while OpenSearch was still out of date must not stay.
        if not await cache.forget_all():
            print("Redis is not running, so there is no cache to clear")
    except WordSearchUnavailableError as error:
        raise SystemExit(f"{error}. Search by meaning still works.") from error
    finally:
        await cache.close()
        await word_index.close()
        await engine.dispose()


def main() -> None:
    argparse.ArgumentParser(description="Prepare stored labels for search.").parse_args()
    asyncio.run(_run())
