"""Measure search quality on questions with known answers: `rxassist-evaluate`"""

import argparse
import asyncio
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median, quantiles
from time import perf_counter
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from rxassist_core import catalog
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.retrieval.embedding import BgeEmbedder
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.reranking import CrossEncoderReranker
from rxassist_core.retrieval.search import Searcher, SearchMethod, SearchOutcome
from rxassist_core.retrieval.word_index import OpenSearchIndex

TOP = 5

SectionKey = tuple[UUID, int]


class Evidence(BaseModel, extra="forbid"):
    label: str
    section: int
    passage: str


class Question(BaseModel, extra="forbid"):
    id: str
    category: str
    question: str
    # What a good answer decides. Older sets only say whether there is evidence.
    expected: Literal["answer", "not_in_labels", "personal_advice"] | None = None
    # Every section from which a reader could answer. Empty if the labels cannot answer.
    evidence: list[Evidence]


class LabelReference(BaseModel, extra="forbid"):
    set_id: UUID
    version: int


class Dataset(BaseModel, extra="forbid"):
    split: str
    labels: dict[str, LabelReference]
    questions: list[Question]

    def relevant(self, question: Question) -> set[SectionKey]:
        return {(self.labels[item.label].set_id, item.section) for item in question.evidence}


class DatasetError(Exception):
    """The questions do not match the stored labels."""


@dataclass(frozen=True)
class Metrics:
    recall: float
    precision: float
    hit: float
    reciprocal_rank: float
    ndcg: float


def measure(found: Sequence[SectionKey], relevant: set[SectionKey]) -> Metrics:
    """Score the first five results of one question."""
    hits = [key in relevant for key in found[:TOP]]
    gain = sum(1 / math.log2(rank + 1) for rank, hit in enumerate(hits, start=1) if hit)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(relevant), TOP) + 1))
    return Metrics(
        recall=sum(hits) / len(relevant),
        precision=sum(hits) / TOP,
        hit=float(any(hits)),
        reciprocal_rank=1 / (hits.index(True) + 1) if any(hits) else 0.0,
        ndcg=gain / ideal,
    )


async def check_dataset(session: AsyncSession, dataset: Dataset) -> None:
    """Make sure every quoted passage is where the dataset says it is."""
    problems = []
    texts: dict[tuple[str, int], str] = {}
    for name, reference in dataset.labels.items():
        current = await catalog.get_label_version(session, reference.set_id)
        if current is None or current.version != reference.version:
            problems.append(f"{name}: version {reference.version} is not the current version")
            continue
        for section in await catalog.list_sections(session, current):
            texts[name, section.position] = section.text
    for question in dataset.questions:
        for item in question.evidence:
            if item.passage not in texts.get((item.label, item.section), ""):
                problems.append(f"{question.id}: passage not found in {item.label} {item.section}")
    if problems:
        raise DatasetError("\n".join(problems))


async def evaluate(
    session: AsyncSession,
    searcher: Searcher,
    dataset: Dataset,
    method: SearchMethod,
    match_medication: bool,
) -> dict[str, object]:
    async def search(question: str) -> SearchOutcome:
        outcome = await searcher.search(
            session, question, method=method, match_medication=match_medication, limit=TOP
        )
        if not outcome.complete:
            raise SystemExit("OpenSearch is not available, so the results would be misleading.")
        return outcome

    await search("warm up")  # Leave loading the models out of the timing.
    questions = []
    scores = []
    times = []
    for question in dataset.questions:
        relevant = dataset.relevant(question)
        if not relevant:
            continue
        started = perf_counter()
        outcome = await search(question.question)
        times.append((perf_counter() - started) * 1000)
        found = [(passage.set_id, passage.section_position) for passage in outcome.passages]
        scores.append(measure(found, relevant))
        ranks = [rank for rank, key in enumerate(found, start=1) if key in relevant]
        questions.append({"id": question.id, "relevant": len(relevant), "relevant_ranks": ranks})
    return {
        "method": method.value,
        "match_medication": match_medication,
        "answerable_questions": len(scores),
        "recall_at_5": round(mean(score.recall for score in scores), 3),
        "precision_at_5": round(mean(score.precision for score in scores), 3),
        "hit_rate_at_5": round(mean(score.hit for score in scores), 3),
        "mrr_at_5": round(mean(score.reciprocal_rank for score in scores), 3),
        "ndcg_at_5": round(mean(score.ndcg for score in scores), 3),
        "median_ms": round(median(times), 1),
        "p95_ms": round(quantiles(times, n=20)[-1], 1),
        "questions": questions,
    }


async def _run(datasets: list[Dataset]) -> list[dict[str, object]]:
    settings = get_settings()
    engine = create_engine(settings)
    word_index = OpenSearchIndex(settings)
    searcher = Searcher(
        BgeEmbedder(settings), word_index, CrossEncoderReranker(settings), index_version(settings)
    )
    reports: list[dict[str, object]] = []
    try:
        async with AsyncSession(engine) as session:
            for dataset in datasets:
                await check_dataset(session, dataset)
            for dataset in datasets:
                results = [
                    await evaluate(session, searcher, dataset, method, match_medication)
                    for match_medication in (False, True)
                    for method in SearchMethod
                ]
                reports.append(
                    {
                        "split": dataset.split,
                        "index": index_version(settings),
                        "reranker": f"{settings.reranker_model}@{settings.reranker_revision[:8]}",
                        "results": results,
                    }
                )
    finally:
        await word_index.close()
        await engine.dispose()
    return reports


def _table(report: dict[str, Any]) -> str:
    columns = {
        "method": "method",
        "match_medication": "filter",
        "hit_rate_at_5": "hit",
        "recall_at_5": "recall",
        "precision_at_5": "precision",
        "mrr_at_5": "mrr",
        "ndcg_at_5": "ndcg",
        "median_ms": "median ms",
        "p95_ms": "p95 ms",
    }
    lines = [f"{report['split']} ({report['results'][0]['answerable_questions']} answerable)"]
    rows = [columns, *report["results"]]
    lines += ["".join(f"{row[key]!s:>11}" for key in columns) for row in rows]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure search quality.")
    parser.add_argument("questions", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, help="save every rank as JSON")
    arguments = parser.parse_args()
    datasets = [Dataset.model_validate_json(path.read_text()) for path in arguments.questions]
    reports = asyncio.run(_run(datasets))
    print("\n\n".join(_table(report) for report in reports))
    if arguments.output:
        arguments.output.write_text(json.dumps(reports, indent=2) + "\n")
