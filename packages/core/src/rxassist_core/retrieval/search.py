"""Find label passages for a question."""

import asyncio
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import UUID

from sqlalchemy import ColumnElement, cast, exists, func, select
from sqlalchemy.dialects.postgresql import TSQUERY, distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import Text

from rxassist_core.catalog import NamedLabel, current_version, named_labels
from rxassist_core.models import Chunk, Label, LabelCategory, LabelVersion, Section
from rxassist_core.retrieval.embedding import Embedder
from rxassist_core.retrieval.reranking import Reranker
from rxassist_core.retrieval.spelling import correct
from rxassist_core.retrieval.word_index import Candidate, WordIndex, WordSearchUnavailableError

# How many sections each search contributes before the lists are combined.
CANDIDATES = 50
# How many combined sections the reranker reads. It takes most of the search time, so it reads fewer
# where that finds as much: up to five results from chosen labels. In all labels it needs the full
# number, or it misses more sections (docs/benchmark-results.md).
RERANK_CANDIDATES = 20
NARROW_CANDIDATES = 8
NARROW_LIMIT = 5
# From the paper that introduced reciprocal rank fusion. Larger values make the first
# places count less.
FUSION_CONSTANT = 60


class SearchMethod(StrEnum):
    KEYWORD = "keyword"
    """PostgreSQL full-text search. The Phase 4 baseline."""
    BM25 = "bm25"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"
    """BM25 and semantic results, combined by rank."""
    RERANKED = "reranked"
    """Hybrid results, put in order by a model that reads them with the question."""


class IndexNotReadyError(Exception):
    """No label has been prepared for search with the current settings."""


@dataclass(frozen=True)
class Passage:
    set_id: UUID
    version: int
    category: LabelCategory
    label_title: str
    manufacturer: str
    section_position: int
    context: str
    text: str
    start_offset: int
    end_offset: int
    # Methods use different scales. Compare scores only within one search.
    score: float

    @property
    def headings(self) -> str:
        """The headings above the passage, without the medication that starts the context."""
        return self.context.partition(") > ")[2]


@dataclass(frozen=True)
class SearchOutcome:
    passages: list[Passage]
    # The medications named in the question, if the search was limited to their labels.
    medications: list[str]
    # False if BM25 should have been used but OpenSearch was not available.
    complete: bool = True


def candidates_for(limit: int, *, narrowed: bool) -> int:
    return NARROW_CANDIDATES if narrowed and limit <= NARROW_LIMIT else RERANK_CANDIDATES


def fuse(*rankings: Sequence[Candidate]) -> list[Candidate]:
    """Combine rankings by position, because their scores cannot be compared.

    A section that several searches found gathers points from each of them.
    """
    points: dict[int, float] = {}
    best: dict[int, tuple[int, Candidate]] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            points[item.section_id] = points.get(item.section_id, 0) + 1 / (FUSION_CONSTANT + rank)
            # Show the passage that a search ranked highest.
            if item.section_id not in best or rank < best[item.section_id][0]:
                best[item.section_id] = rank, item
    combined = [replace(item, score=points[key]) for key, (_, item) in best.items()]
    return sorted(combined, key=lambda item: -item.score)


# Combinations and spellings that RxNorm does not list as a brand of one ingredient. They only
# ever lead to their own labels.
MORE_BRANDS = ("DayQuil", "Excedrin", "Gas-X", "Neosporin", "NicoDerm", "NyQuil", "Robitussin")


def match_medications(
    question: str, labels: Sequence[NamedLabel], *, misspelled: bool = True
) -> dict[str, set[int]]:
    """Find medications named in a question, with the IDs of their labels.

    A brand leads to its own labels. Without any, it leads to labels with the same ingredient,
    because a generic answers a question about Zoloft too. Product titles do not count: many
    are only a description or a store, such as "Laxative" or "Equate".

    Misspelled ingredients count as well, unless `misspelled` is off. Brands do not, because many
    are one letter away from an ordinary word, such as "Medicone".
    """
    asked = f" {_words(question)} "
    if misspelled:
        asked += f"{' '.join(_corrected(asked.split(), labels))} "
    named = [label for label in labels if f" {_words(label.medication)} " in asked]
    brands = {brand for label in labels for brand in label.brand_names}
    for brand in {
        name for item in brands.union(MORE_BRANDS) if f" {(name := _words(item))} " in asked
    }:
        own = [label for label in labels if f" {brand} " in f" {_words(label.product)} "]
        named += own or [label for label in labels if brand in map(_words, label.brand_names)]
    found: dict[str, set[int]] = {}
    for label in named:
        found.setdefault(label.medication, set()).add(label.label_id)
    return found


def _corrected(words: Sequence[str], labels: Sequence[NamedLabel]) -> list[str]:
    ingredients = {name for label in labels if " " not in (name := _words(label.medication))}
    known = {
        word
        for label in labels
        for name in (label.medication, label.product, *label.brand_names, *MORE_BRANDS)
        for word in _words(name).split()
    }
    guesses = [correct(word, ingredients) for word in words if word not in known]
    return [name for name in guesses if name]


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


class Searcher:
    """Searches the current label versions. Returns one passage for each section."""

    def __init__(
        self, embedder: Embedder, word_index: WordIndex, reranker: Reranker, index_version: str
    ) -> None:
        self._embedder = embedder
        self._word_index = word_index
        self._reranker = reranker
        self._index_version = index_version

    async def search(
        self,
        session: AsyncSession,
        question: str,
        *,
        method: SearchMethod,
        set_id: UUID | None = None,
        match_medication: bool = True,
        label_ids: Collection[int] | None = None,
        limit: int = 5,
    ) -> SearchOutcome:
        """Search the labels of `set_id`, of `label_ids`, or of the medications named."""
        medications: dict[str, set[int]] = {}
        if label_ids is not None:
            pass
        elif set_id is not None:
            label_ids = set(await session.scalars(select(Label.id).where(Label.set_id == set_id)))
        elif match_medication:
            medications = match_medications(question, await named_labels(session))
            if medications:
                label_ids = set().union(*medications.values())

        complete = True
        match method:
            case SearchMethod.KEYWORD:
                found = await self._by_keyword(session, question, label_ids, limit)
            case SearchMethod.BM25:
                found = await self._word_index.search(question, label_ids=label_ids, limit=limit)
            case SearchMethod.SEMANTIC:
                found = await self._by_meaning(session, question, label_ids, limit)
            case SearchMethod.HYBRID | SearchMethod.RERANKED:
                by_words, by_meaning = await asyncio.gather(
                    self._by_words_if_available(question, label_ids),
                    self._by_meaning(session, question, label_ids, CANDIDATES),
                )
                complete = by_words is not None
                found = fuse(by_words or [], by_meaning)
                if method is SearchMethod.RERANKED:
                    found = found[: candidates_for(limit, narrowed=label_ids is not None)]
                else:
                    found = found[:limit]

        passages = await self._read(session, found)
        if not passages:
            await self._check_index(session)
        if method is SearchMethod.RERANKED:
            texts = [f"{passage.context}\n{passage.text}" for passage in passages]
            scores = await asyncio.to_thread(self._reranker.score, question, texts)
            rescored = [
                replace(passage, score=score)
                for passage, score in zip(passages, scores, strict=True)
            ]
            passages = sorted(rescored, key=lambda passage: -passage.score)[:limit]
        return SearchOutcome(passages, sorted(medications), complete)

    async def _by_words_if_available(
        self, question: str, label_ids: Collection[int] | None
    ) -> list[Candidate] | None:
        try:
            return await self._word_index.search(question, label_ids=label_ids, limit=CANDIDATES)
        except WordSearchUnavailableError:
            return None

    async def _by_meaning(
        self, session: AsyncSession, question: str, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]:
        vector = await asyncio.to_thread(self._embedder.embed_query, question)
        score = 1 - Chunk.embedding.cosine_distance(vector)
        return await self._rank(session, score, [], label_ids, limit)

    async def _by_keyword(
        self, session: AsyncSession, question: str, label_ids: Collection[int] | None, limit: int
    ) -> list[Candidate]:
        # Questions rarely share every word with the answer, so any word may match.
        all_words = cast(func.plainto_tsquery("english", question), Text)
        any_word = cast(func.replace(all_words, "&", "|"), TSQUERY)
        # 1 divides by the logarithm of the length, so long passages do not win by size.
        score = func.ts_rank(Chunk.search_vector, any_word, 1)
        matches = Chunk.search_vector.bool_op("@@")(any_word)
        return await self._rank(session, score, [matches], label_ids, limit)

    async def _rank(
        self,
        session: AsyncSession,
        score: ColumnElement[float],
        conditions: list[ColumnElement[bool]],
        label_ids: Collection[int] | None,
        limit: int,
    ) -> list[Candidate]:
        if label_ids is not None:
            conditions = [*conditions, LabelVersion.label_id.in_(label_ids)]
        best = (
            select(Chunk.id, Chunk.section_id, score.label("score"))
            .join(Section, Section.id == Chunk.section_id)
            .join(LabelVersion, LabelVersion.id == Section.label_version_id)
            .where(*self._searchable(), *conditions)
            .ext(distinct_on(Chunk.section_id))
            .order_by(Chunk.section_id, score.desc(), Chunk.id)
            .subquery()
        )
        rows = await session.execute(
            select(best.c.id, best.c.section_id, best.c.score)
            .order_by(best.c.score.desc(), best.c.id)
            .limit(limit)
        )
        return [Candidate(row.id, row.section_id, row.score) for row in rows]

    async def _read(self, session: AsyncSession, found: Sequence[Candidate]) -> list[Passage]:
        """Read the passages from PostgreSQL, in the given order.

        OpenSearch may be out of date. Whatever is no longer current is left out here.
        """
        rows = await session.execute(
            select(
                Chunk.id,
                Label.set_id,
                LabelVersion.version,
                LabelVersion.category,
                LabelVersion.title.label("label_title"),
                LabelVersion.manufacturer,
                Section.position.label("section_position"),
                Chunk.context,
                Chunk.text,
                Chunk.start_offset,
                Chunk.end_offset,
            )
            .join(Section, Section.id == Chunk.section_id)
            .join(LabelVersion, LabelVersion.id == Section.label_version_id)
            .join(Label, Label.id == LabelVersion.label_id)
            .where(*self._searchable(), Chunk.id.in_([item.chunk_id for item in found]))
        )
        by_id = {row.id: row for row in rows}
        return [
            Passage(
                set_id=row.set_id,
                version=row.version,
                category=LabelCategory(row.category),
                label_title=row.label_title,
                manufacturer=row.manufacturer,
                section_position=row.section_position,
                context=row.context,
                text=row.text,
                start_offset=row.start_offset,
                end_offset=row.end_offset,
                score=item.score,
            )
            for item in found
            if (row := by_id.get(item.chunk_id))
        ]

    def _searchable(self) -> list[ColumnElement[bool]]:
        return [
            Chunk.index_version == self._index_version,
            LabelVersion.version == current_version(),
        ]

    async def _check_index(self, session: AsyncSession) -> None:
        if not await session.scalar(
            select(exists().where(Chunk.index_version == self._index_version))
        ):
            raise IndexNotReadyError("Run rxassist-index to prepare the labels for search.")
