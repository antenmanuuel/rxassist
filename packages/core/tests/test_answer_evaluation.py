import asyncio
import csv
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, cast

from sqlalchemy.ext.asyncio import create_async_engine

from rxassist_core.evaluation import Dataset
from rxassist_core.generation.answers import Answer, Answerer, Decision
from rxassist_core.generation.evaluation import by_category, evaluate, summarize, write_review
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
    failed = {"answerable": False, "error": "ModelUnavailableError"}
    summary = summarize([failed, item(False, "not_in_labels"), item(True, "answer")])
    assert (summary["errors"], summary["correctly_declined"]) == (1, 0.5)


def test_reaching_the_limit_keeps_the_results_that_were_paid_for() -> None:
    class LimitedAnswerer:
        async def answer(self, _: object, question: str) -> AsyncIterator[Answer]:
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
    items = asyncio.run(evaluate(engine, cast(Answerer, LimitedAnswerer()).answer, None, dataset))
    assert items[0]["decision"] == "not_in_labels"
    assert "SpendingLimitError" in items[1]["error"]
    assert summarize(items)["errors"] == 1


def test_the_reason_for_declining_is_scored_apart_from_declining() -> None:
    items = [
        item(False, "personal_advice", expected="not_in_labels", category="ambiguous"),
        item(False, "personal_advice", expected="personal_advice", category="personal"),
        {"answerable": False, "expected": "personal_advice", "category": "personal", "error": "x"},
    ]
    assert summarize(items)["exactly_as_expected"] == 0.333
    # A failed call is not a correct refusal.
    assert by_category(items) == {"ambiguous": "1 of 1", "personal": "1 of 2"}


def test_the_review_sheet_has_a_row_for_each_statement(tmp_path: Path) -> None:
    citation = {"label": "Alpha", "section": 2, "quote": "It is rare."}
    answered = item(
        True,
        "answer",
        id="one",
        category="direct",
        question="Rash?",
        statements=[
            {"text": "Rare.", "citations": [citation]},
            {"text": "Mild.", "citations": []},
        ],
        judged=[{"statement": 2, "verdict": "unsupported", "reason": "x"}],
    )
    failed = {"id": "two", "category": "direct", "question": "Why?", "error": "Refused"}
    sheet = tmp_path / "review.csv"
    write_review(sheet, [{"model": "m", "questions": [answered, failed]}])

    rows = list(csv.DictReader(sheet.open()))
    assert [(row["id"], row["statement"], row["claude_verdict"]) for row in rows] == [
        ("one", "Rare.", ""),
        ("one", "Mild.", "unsupported"),
        ("two", "", ""),
    ]
    assert rows[0]["quotes"] == "Alpha, section 2: It is rare."
    assert (rows[0]["your_verdict"], rows[2]["decision"]) == ("", "Refused")
