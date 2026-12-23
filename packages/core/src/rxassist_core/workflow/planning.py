"""Decisions in the workflow that plain code makes: what kind of question, which searches, and
whether their results are good enough. None of them calls a model.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from rxassist_core.retrieval.search import Passage

# More searches cost time and spread the eight sources too thin.
MAX_TASKS = 4


class Intent(StrEnum):
    PERSONAL = "personal"
    """A person has to help: an emergency, a crisis, or someone who should ask first."""
    UNNAMED = "unnamed"
    """An amount is asked for, but no medicine is named."""
    SYMPTOM = "symptom"
    """Products whose labels name the symptom."""
    COMPARISON = "comparison"
    """Two or more medications are named."""
    LOOKUP = "lookup"
    """Anything else, from one search."""


@dataclass(frozen=True)
class Task:
    query: str
    # The medication whose labels are searched, or None for every label.
    medication: str | None
    label_ids: frozenset[int] | None


@dataclass(frozen=True)
class Found:
    task: Task
    passages: list[Passage]
    # False if word search was unavailable.
    complete: bool
    round: int


def split_parts(question: str) -> list[str]:
    """Separate questions asked together: "Can it cause a rash? Is it safe with alcohol?"."""
    parts = [part.strip() for part in re.split(r"(?<=\?)\s+", question) if part.strip()]
    return parts if len(parts) > 1 else [question.strip()]


def plan(question: str, medications: Mapping[str, Sequence[int]]) -> list[Task]:
    """One search for each part of the question and each medication named in it.

    Searching for two medications at once can return passages from one label only. A search
    for each makes sure that both labels are read.
    """
    parts = split_parts(question)
    if not medications:
        return [Task(part, None, None) for part in parts][:MAX_TASKS]
    return [
        Task(part, name, frozenset(ids))
        for part in parts
        for name, ids in sorted(medications.items())
    ][:MAX_TASKS]


def intent_of(medications: Mapping[str, Sequence[int]]) -> Intent:
    return Intent.COMPARISON if len(medications) > 1 else Intent.LOOKUP


def is_weak(found: Found, min_score: float | None) -> bool:
    """Nothing found, or nothing close enough to the question by the reranker's judgement."""
    if not found.passages:
        return True
    return min_score is not None and max(item.score for item in found.passages) < min_score


def widen(task: Task) -> Task:
    """The one retry: name the medication in the query, which helps both kinds of search.

    Without a medication there is nothing to add, so the same search would find the same.
    """
    if task.medication is None or task.medication.lower() in task.query.lower():
        return task
    return Task(f"{task.medication}: {task.query}", task.medication, task.label_ids)


def combine(results: Sequence[Found], limit: int) -> list[Passage]:
    """Take passages in turns from each search, best first, so that each one is represented."""
    queues = [list(found.passages) for found in results]
    combined: list[Passage] = []
    seen: set[tuple[object, ...]] = set()
    while len(combined) < limit and any(queues):
        for queue in queues:
            while queue:
                passage = queue.pop(0)
                key = (
                    passage.set_id,
                    passage.version,
                    passage.section_position,
                    passage.start_offset,
                )
                if key not in seen:
                    seen.add(key)
                    combined.append(passage)
                    break
            if len(combined) == limit:
                break
    return combined
