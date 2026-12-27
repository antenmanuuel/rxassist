import asyncio
import json
from dataclasses import replace
from typing import Any
from uuid import UUID

import httpx2
import pytest
from claude_data import fake_client, reply
from search_data import WordEmbedder, add_indexed_labels
from sqlalchemy.ext.asyncio import create_async_engine
from test_answers import EqualReranker, add_headache_product, passage

from rxassist_core.config import Settings
from rxassist_core.generation.answers import Answer, Decision, Stage
from rxassist_core.generation.writer import Writer
from rxassist_core.retrieval.indexing import index_version
from rxassist_core.retrieval.search import Searcher
from rxassist_core.retrieval.word_index import OpenSearchIndex
from rxassist_core.workflow.graph import COMPARISON_NOTE, RETRY_NOTE, Workflow
from rxassist_core.workflow.planning import (
    MAX_TASKS,
    Found,
    Task,
    combine,
    is_weak,
    plan,
    split_parts,
    widen,
)

# Planning, with plain code only.


def test_questions_asked_together_are_searched_separately() -> None:
    assert split_parts("Can it cause a rash?  Is it safe with alcohol?") == [
        "Can it cause a rash?",
        "Is it safe with alcohol?",
    ]
    assert split_parts(" What about a rash? ") == ["What about a rash?"]


def test_each_medication_gets_its_own_search() -> None:
    tasks = plan("Compare the rash warnings", {"betaine": [2], "alphaine": [1, 3]})
    assert tasks == [
        Task("Compare the rash warnings", "alphaine", frozenset({1, 3})),
        Task("Compare the rash warnings", "betaine", frozenset({2})),
    ]
    assert plan("Any rash?", {}) == [Task("Any rash?", None, None)]
    many = plan("A? B? C?", {"x": [1], "y": [2]})
    assert len(many) == MAX_TASKS


def test_a_weak_search_is_widened_once_with_the_medication() -> None:
    task = Task("rash?", "alphaine", frozenset({1}))
    assert widen(task) == Task("alphaine: rash?", "alphaine", frozenset({1}))
    # Nothing to add.
    assert widen(widen(task)) == widen(task)
    assert widen(Task("rash?", None, None)) == Task("rash?", None, None)

    found = Found(task, [replace(passage("Rash."), score=0.2)], True, 1)
    assert not is_weak(found, None)
    assert is_weak(found, 0.5)
    assert is_weak(replace(found, passages=[]), None)


def test_passages_are_taken_in_turns_from_each_search() -> None:
    first = [replace(passage(f"A{n}.", start=n * 10), score=1) for n in range(3)]
    second = [replace(item, set_id=UUID(int=2)) for item in first]
    task = Task("q", None, None)
    combined = combine([Found(task, first, True, 1), Found(task, second + first, True, 1)], 4)
    assert [(item.set_id.int, item.start_offset) for item in combined] == [
        (1, 0),
        (2, 0),
        (1, 10),
        (2, 10),
    ]
    # A passage that both found appears once.
    assert len(combine([Found(task, first, True, 1)] * 2, 8)) == 3


# The whole graph, with the test labels and a fake Claude.

GOOD = {
    "decision": "answer",
    "statements": [
        {"text": "Beta: rare.", "citations": [{"quote": "A rash is rare.", "source": 1}]},
    ],
    "fully_answered": True,
}
COMPARED = {
    "decision": "answer",
    "statements": [
        {"text": "Beta: rare.", "citations": [{"quote": "A rash is rare.", "source": 2}]},
    ],
    "fully_answered": True,
}
BAD = {
    "decision": "answer",
    "statements": [
        {"text": "Made up.", "citations": [{"quote": "Not in any label at all.", "source": 1}]},
    ],
    "fully_answered": True,
}


def run(
    database: str, question: str, *drafts: object, min_score: float | None = None
) -> tuple[list[object], list[dict[str, Any]]]:
    requests: list[dict[str, Any]] = []
    replies = iter(drafts)

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return reply(next(replies))

    async def go() -> list[object]:
        settings = Settings()
        engine = create_async_engine(database)
        word_index = OpenSearchIndex(settings)
        try:
            await add_indexed_labels(engine)
            await add_headache_product(engine)
            searcher = Searcher(
                WordEmbedder(), word_index, EqualReranker(), index_version(settings)
            )
            writer = Writer(fake_client(handle), engine, settings)
            workflow = Workflow(engine, searcher, writer, min_score)
            return [event async for event in workflow.answer(question)]
        finally:
            await word_index.close()
            await engine.dispose()

    return asyncio.run(go()), requests


def system_of(request: dict[str, Any]) -> str:
    system = request["system"]
    return system if isinstance(system, str) else "".join(part["text"] for part in system)


@pytest.mark.integration
def test_a_comparison_reads_both_labels(database: str) -> None:
    # Sources alternate between the labels: Alpha's best first, then Beta's.
    events, [request] = run(database, "Compare the rash warnings of Alpha and Beta", COMPARED)

    assert events[:3] == [Stage.SEARCHING, Stage.WRITING, Stage.CHECKING]
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert answer.decision is Decision.ANSWER
    assert answer.medications == ["Alphaine", "Betaine"]
    prompt = request["messages"][0]["content"]
    assert "Label: Alpha" in prompt and "Label: Beta" in prompt
    assert COMPARISON_NOTE.strip() in system_of(request)


@pytest.mark.integration
def test_a_rejected_draft_is_written_once_more(database: str) -> None:
    events, requests = run(database, "Can Beta cause a rash?", BAD, GOOD)

    assert len(requests) == 2
    assert RETRY_NOTE.strip() not in system_of(requests[0])
    assert RETRY_NOTE.strip() in system_of(requests[1])
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert [item.text for item in answer.statements] == ["Beta: rare."]
    # Both calls are paid for, and both are counted.
    assert answer.input_tokens == 2000


@pytest.mark.integration
def test_claude_writes_at_most_twice(database: str) -> None:
    events, requests = run(database, "Can Beta cause a rash?", BAD, BAD, GOOD)

    assert len(requests) == 2
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert answer.decision is Decision.NOT_IN_LABELS
    assert answer.statements == []


@pytest.mark.integration
def test_a_person_is_needed_and_claude_is_not_asked(database: str) -> None:
    events, requests = run(database, "I have chest pain, what can I take?")

    assert requests == []
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert answer.decision is Decision.PERSONAL_ADVICE


@pytest.mark.integration
@pytest.mark.parametrize(
    "question",
    ["How many can I take?", "How many Unknownol can I take?", "How many Alphaene can I take?"],
)
def test_an_amount_without_a_known_medicine_is_asked_back(database: str, question: str) -> None:
    events, requests = run(database, question)

    assert requests == []
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert (answer.decision, answer.passages) == (Decision.WHICH_MEDICINE, [])


@pytest.mark.integration
def test_an_amount_of_a_named_medicine_is_searched(database: str) -> None:
    # Too weak for the test reranker, but it was searched and not asked back.
    events, _ = run(database, "How much Beta can I take?", min_score=2)

    answer = events[-1]
    assert isinstance(answer, Answer)
    assert (answer.decision, answer.medications) == (Decision.NOT_IN_LABELS, ["Betaine"])


@pytest.mark.integration
def test_weak_evidence_is_retried_then_declined_without_claude(database: str) -> None:
    # Every passage scores 1 with the test reranker, so none passes.
    events, requests = run(database, "Can Beta cause a rash?", min_score=2)

    assert requests == []
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert answer.decision is Decision.NOT_IN_LABELS
    assert answer.medications == ["Betaine"]


@pytest.mark.integration
def test_a_symptom_answer_uses_the_products_without_a_search(database: str) -> None:
    draft = {
        "decision": "answer",
        "statements": [
            {
                "text": "Gamma: headache.",
                "citations": [{"quote": "Relieves headache.", "source": 1}],
            }
        ],
        "fully_answered": True,
    }
    events, [request] = run(database, "I have a headache", draft)

    assert "<products>" in request["messages"][0]["content"]
    answer = events[-1]
    assert isinstance(answer, Answer)
    assert answer.decision is Decision.ANSWER
