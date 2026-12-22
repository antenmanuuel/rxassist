"""Measure whether the assistant chooses the right tools: `scripts/evaluate_assistant.py`

Every run makes paid Claude calls. They count towards the monthly spending limit.
"""

import argparse
import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Any, Literal

from pydantic import BaseModel

from rxassist_agent.assistant import Assistant, AssistantAnswer, ToolFinished, ToolStarted
from rxassist_core.generation.claude import (
    ClaudeRefusedError,
    ClaudeUnavailableError,
    UnusableOutputError,
)
from rxassist_core.generation.spending import SpendingLimitError

# Questions answered at the same time.
PARALLEL = 4
FAILURES = (
    ClaudeRefusedError,
    ClaudeUnavailableError,
    SpendingLimitError,
    TimeoutError,
    UnusableOutputError,
)


class Question(BaseModel):
    id: str
    question: str
    tools: list[str]
    also_fine: list[str]
    decision: Literal["answer", "not_in_labels", "personal_advice"]


class Outcome(BaseModel):
    id: str
    question: str
    tools: list[str]
    failed_tools: int = 0
    missing: list[str]
    wrong: list[str]
    decision: str | None = None
    decision_expected: str
    statements: list[str] = []
    removed: int = 0
    fully_answered: bool = False
    stores: int = 0
    seconds: float
    cost_usd: float = 0
    failure: str | None = None

    @property
    def right_tools(self) -> bool:
        return self.failure is None and not self.missing and not self.wrong


def compare_tools(question: Question, used: Sequence[str]) -> tuple[list[str], list[str]]:
    """The tools that are missing, and those that the question does not need."""
    missing = [tool for tool in question.tools if tool not in used]
    fine = {*question.tools, *question.also_fine}
    return missing, sorted({tool for tool in used if tool not in fine})


async def ask(assistant: Assistant, question: Question) -> Outcome:
    started = perf_counter()
    used: list[str] = []
    failed_tools = 0
    details: dict[str, Any] = {}
    try:
        async for event in assistant.answer(question.question, purpose="assistant-evaluation"):
            match event:
                case ToolStarted():
                    used.append(event.name)
                case ToolFinished():
                    failed_tools += not event.ok
                case AssistantAnswer():
                    details = {
                        "decision": event.answer.decision.value,
                        "statements": [item.text for item in event.answer.statements],
                        "removed": len(event.answer.problems),
                        "fully_answered": event.answer.fully_answered,
                        "stores": len(event.stores),
                        "cost_usd": float(event.answer.cost),
                    }
    except FAILURES as error:
        # One failed question must not lose the paid results of the others.
        details = {"failure": type(error).__name__}
    missing, wrong = compare_tools(question, used)
    return Outcome(
        id=question.id,
        question=question.question,
        tools=used,
        failed_tools=failed_tools,
        missing=missing,
        wrong=wrong,
        decision_expected=question.decision,
        seconds=round(perf_counter() - started, 1),
        **details,
    )


def summarize(outcomes: Sequence[Outcome]) -> dict[str, Any]:
    paid = [item for item in outcomes if item.cost_usd]
    return {
        "questions": len(outcomes),
        "completed": sum(item.failure is None for item in outcomes),
        "right_tools": sum(item.right_tools for item in outcomes),
        "right_decision": sum(item.decision == item.decision_expected for item in outcomes),
        "statements_shown": sum(len(item.statements) for item in outcomes),
        "statements_removed": sum(item.removed for item in outcomes),
        "tool_calls": sum(len(item.tools) for item in outcomes),
        "failed_tool_calls": sum(item.failed_tools for item in outcomes),
        "median_seconds": median(item.seconds for item in outcomes),
        "mean_cost_usd": round(mean(item.cost_usd for item in paid), 4) if paid else 0,
        "total_cost_usd": round(sum(item.cost_usd for item in outcomes), 4),
    }


async def evaluate(assistant: Assistant, questions: Sequence[Question]) -> list[Outcome]:
    limit = asyncio.Semaphore(PARALLEL)

    async def one(question: Question) -> Outcome:
        async with limit:
            outcome = await ask(assistant, question)
        print("ok " if outcome.right_tools else "NO ", outcome.id, outcome.tools, outcome.decision)
        return outcome

    return await asyncio.gather(*(one(question) for question in questions))


async def run(assistant: Assistant, model: str) -> None:
    """Read the arguments and run. The caller opens the assistant, which needs the MCP server."""
    parser = argparse.ArgumentParser(description="Measure the assistant. Makes paid calls.")
    parser.add_argument("questions", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    questions = [
        Question.model_validate(item)
        for item in json.loads(arguments.questions.read_text())["questions"]
    ]

    outcomes = await evaluate(assistant, questions)
    summary = summarize(outcomes)
    report = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": model,
        "summary": summary,
        "questions": [item.model_dump() for item in outcomes],
    }
    arguments.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
