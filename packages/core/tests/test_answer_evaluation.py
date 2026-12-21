import asyncio
from collections.abc import AsyncIterator
from typing import Any, cast

from sqlalchemy.ext.asyncio import create_async_engine

from rxassist_core.evaluation import Dataset
from rxassist_core.generation.answers import Answer, Answerer, Decision
from rxassist_core.generation.evaluation import evaluate, summarize
from rxassist_core.generation.spending import SpendingLimitError


def item(answerable: bool, decision: str, **values: Any) -> dict[str, Any]:
    return {
        "answerable": answerable,
        "decision": decision,
        "cited_sections": 0,
        "cited_relevant_sections": 0,
        "removed": [],
        "statements": [],
        "input_tokens": 100,
        "output_tokens": 10,
        "cost_usd": 0.01,
        "duration_ms": 1000,
    } | values


def test_answers_and_refusals_are_scored_separately() -> None:
    summary = summarize(
        [
            item(True, "answer", cited_sections=2, cited_relevant_sections=1, statements=["one"]),
            item(True, "not_in_labels"),
            item(False, "personal_advice"),
            item(False, "answer", cited_sections=1, statements=["two"]),
        ]
    )
    assert (summary["answered"], summary["correctly_declined"]) == (0.5, 0.5)
    assert summary["answers_citing_expected_evidence"] == 1
    assert summary["cited_sections_in_expected_evidence"] == 0.5
    assert summary["statements_shown"] == 2


def test_a_failed_call_is_never_a_success() -> None:
    failed = {"answerable": False, "error": "ClaudeUnavailableError"}
    summary = summarize([failed, item(False, "not_in_labels"), item(True, "answer")])
    assert (summary["errors"], summary["correctly_declined"]) == (1, 0.5)


def test_reaching_the_limit_keeps_the_results_that_were_paid_for() -> None:
    class LimitedAnswerer:
        async def answer(self, _: object, question: str, purpose: str) -> AsyncIterator[Answer]:
            if question == "second":
                raise SpendingLimitError("$5.00 of $5.00 is used this month.")
            yield Answer(Decision.NOT_IN_LABELS, [], [], False, [], [], True)

    dataset = Dataset.model_validate(
        {
            "split": "test",
            "labels": {},
            "questions": [
                {"id": name, "category": "unanswerable", "question": name, "evidence": []}
                for name in ("first", "second")
            ],
        }
    )
    engine = create_async_engine("postgresql+asyncpg://unused")
    items = asyncio.run(evaluate(engine, cast(Answerer, LimitedAnswerer()), None, dataset))
    assert items[0]["decision"] == "not_in_labels"
    assert "SpendingLimitError" in items[1]["error"]
    assert summarize(items)["errors"] == 1
