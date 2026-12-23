"""The answer workflow as a LangGraph graph. See docs/architecture.md.

Plain code decides everything except the wording of the answer. A model writes it, at most
twice, and our checks decide what is shown.
"""

import asyncio
import operator
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Literal, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from langsmith import tracing_context
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from rxassist_core.catalog import named_labels
from rxassist_core.generation.answers import (
    SOURCES,
    SYMPTOM_NOTE,
    SYSTEM,
    Answer,
    Decision,
    Draft,
    Review,
    Stage,
    _within_budget,
    build_prompt,
    review_draft,
)
from rxassist_core.generation.writer import Completion, Writer
from rxassist_core.retrieval.search import Passage, Searcher, SearchMethod, match_medications
from rxassist_core.symptoms import Need, Option, suggest
from rxassist_core.workflow.planning import (
    Found,
    Intent,
    Task,
    combine,
    intent_of,
    is_weak,
    plan,
    widen,
)

# Limits for one question.
MAX_DRAFTS = 2
MAX_ROUNDS = 2
TIMEOUT_SECONDS = 90
SEARCH_TIMEOUT_SECONDS = 20
# Each node run is a step. A normal run takes under ten.
RECURSION_LIMIT = 20

COMPARISON_NOTE = """

The sources come from the labels of several medications. Give each medication its own
statements, name it in them, and cite only its own label. If one label does not cover the
question, say so instead of using another label's text."""

RETRY_NOTE = """

A first draft was rejected because many of its quotes were not found word for word in the
sources. Copy every quote exactly from one source, without changing a word."""

PERSONAL = (Need.EMERGENCY, Need.CRISIS, Need.ASK_FIRST)


def later(current: int, new: int) -> int:
    return max(current, new)


@dataclass(frozen=True)
class Attempt:
    completion: Completion[Draft]
    review: Review


class State(TypedDict, total=False):
    question: str
    match_medication: bool
    purpose: str
    intent: Intent
    medications: dict[str, list[int]]
    options: list[Option]
    every_option: bool
    tasks: list[Task]
    # The search round. Parallel searches report the same one, so the larger is kept.
    round: Annotated[int, later]
    # Each search adds its result. LangGraph merges the parallel ones with this reducer.
    found: Annotated[list[Found], operator.add]
    passages: list[Passage]
    complete: bool
    attempts: Annotated[list[Attempt], operator.add]
    answer: Answer


class SearchInput(TypedDict):
    task: Task
    origin: Task
    round: int


class Workflow:
    def __init__(
        self,
        engine: AsyncEngine,
        searcher: Searcher,
        writer: Writer,
        min_score: float | None = None,
    ) -> None:
        self._sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        self._searcher = searcher
        self._writer = writer
        # The reranker score below which a search found nothing useful. None: only an empty
        # result is weak. No score separated the questions in our sets.
        self._min_score = min_score
        self.graph = self._build()

    async def answer(
        self, question: str, *, match_medication: bool = True, purpose: str = "answer"
    ) -> AsyncIterator[Stage | Answer]:
        """Report each stage, then the checked answer."""
        start: State = {
            "question": question.strip(),
            "match_medication": match_medication,
            "purpose": purpose,
        }
        final: dict[str, Any] = {}
        async with asyncio.timeout(TIMEOUT_SECONDS):
            steps = self.graph.astream(
                start,
                {"recursion_limit": RECURSION_LIMIT},
                stream_mode=["custom", "values"],
            )
            while True:
                # LangGraph sends every question to a tracing service if one is switched on for
                # this computer. Questions can be about someone's health, so it never may.
                with tracing_context(enabled=False):
                    step = await anext(steps, None)
                if step is None:
                    break
                mode, data = step
                if mode == "custom":
                    yield Stage(data)
                else:
                    final = data
        yield final["answer"]

    def _build(self) -> Any:
        graph = StateGraph(State)
        graph.add_node("understand", self._understand)
        graph.add_node(
            "search", self._search, input_schema=SearchInput, timeout=SEARCH_TIMEOUT_SECONDS
        )
        graph.add_node("assess", self._assess)
        graph.add_node("gather", self._gather)
        graph.add_node("write", self._write)
        graph.add_node("finish", self._finish)
        graph.add_node("personal", self._personal)
        graph.add_node("which_medicine", self._which_medicine)
        graph.add_node("abstain", self._abstain)
        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand", self._after_understand, ["personal", "which_medicine", "write", "search"]
        )
        graph.add_edge("search", "assess")
        graph.add_conditional_edges("assess", self._after_assess, ["search", "gather"])
        graph.add_conditional_edges("gather", self._after_gather, ["write", "abstain"])
        graph.add_conditional_edges("write", self._after_write, ["write", "finish"])
        for end in ("finish", "personal", "which_medicine", "abstain"):
            graph.add_edge(end, END)
        return graph.compile()

    # Understanding and planning: code only.

    async def _understand(self, state: State) -> State:
        get_stream_writer()(Stage.SEARCHING.value)
        question = state["question"]
        async with self._sessions() as session:
            suggestions = await suggest(session, question)
            if suggestions.need in PERSONAL:
                return {"intent": Intent.PERSONAL}
            if suggestions.need is Need.WHICH_MEDICINE:
                return {"intent": Intent.UNNAMED}
            if suggestions.need is Need.OPTIONS:
                passages, every_option = _within_budget(suggestions.options)
                return {
                    "intent": Intent.SYMPTOM,
                    "options": suggestions.options,
                    "every_option": every_option,
                    "passages": passages,
                    "complete": True,
                }
            found = (
                match_medications(question, await named_labels(session))
                if state["match_medication"]
                else {}
            )
        medications = {name: sorted(ids) for name, ids in found.items()}
        return {
            "intent": intent_of(medications),
            "medications": medications,
            "tasks": plan(question, medications),
            "round": 1,
        }

    def _after_understand(self, state: State) -> str | list[Send]:
        match state["intent"]:
            case Intent.PERSONAL:
                return "personal"
            case Intent.UNNAMED:
                return "which_medicine"
            case Intent.SYMPTOM:
                return "write"
            case _:
                return [
                    Send("search", SearchInput(task=task, origin=task, round=1))
                    for task in state["tasks"]
                ]

    # Searching: in parallel, one database session each.

    async def _search(self, state: SearchInput) -> State:
        task = state["task"]
        async with self._sessions() as session:
            outcome = await self._searcher.search(
                session,
                task.query,
                method=SearchMethod.RERANKED,
                match_medication=False,
                label_ids=task.label_ids,
                limit=SOURCES,
            )
        found = Found(state["origin"], outcome.passages, outcome.complete, state["round"])
        return {"found": [found], "round": state["round"]}

    async def _assess(self, state: State) -> State:
        return {}

    def _after_assess(self, state: State) -> Literal["gather"] | list[Send]:
        """Retry each weak search once, if there is a way to widen it."""
        round_ = state["round"]
        if round_ >= MAX_ROUNDS:
            return "gather"
        retries = [
            Send("search", SearchInput(task=wider, origin=found.task, round=round_ + 1))
            for found in state["found"]
            if found.round == round_
            and is_weak(found, self._min_score)
            and (wider := widen(found.task)) != found.task
        ]
        return retries or "gather"

    async def _gather(self, state: State) -> State:
        # For each planned search, its best attempt: the retry if it found something useful.
        best: dict[Task, Found] = {}
        for found in sorted(state["found"], key=lambda item: item.round):
            if found.task not in best or not is_weak(found, self._min_score):
                best[found.task] = found
        useful = [
            best[task]
            for task in state["tasks"]
            if task in best and not is_weak(best[task], self._min_score)
        ]
        return {
            "passages": combine(useful, SOURCES),
            "complete": all(found.complete for found in best.values()),
        }

    def _after_gather(self, state: State) -> Literal["write", "abstain"]:
        return "write" if state["passages"] else "abstain"

    # Writing and checking.

    async def _write(self, state: State) -> State:
        write = get_stream_writer()
        write(Stage.WRITING.value)
        system = SYSTEM
        if state["intent"] is Intent.SYMPTOM:
            system += SYMPTOM_NOTE
        if state["intent"] is Intent.COMPARISON:
            system += COMPARISON_NOTE
        if state.get("attempts"):
            system += RETRY_NOTE
        options = state.get("options", [])
        completion = await self._writer.ask(
            state["purpose"],
            system,
            build_prompt(state["question"], state["passages"], options),
            Draft,
        )
        write(Stage.CHECKING.value)
        review = review_draft(completion.output, state["passages"], options)
        return {"attempts": [Attempt(completion, review)]}

    def _after_write(self, state: State) -> Literal["write", "finish"]:
        """Write once more if our checks removed more statements than they kept."""
        attempts = state["attempts"]
        last = attempts[-1]
        rejected = Decision(last.completion.output.decision) is Decision.ANSWER and len(
            last.review.problems
        ) > len(last.review.statements)
        return "write" if rejected and len(attempts) < MAX_DRAFTS else "finish"

    async def _finish(self, state: State) -> State:
        attempts = state["attempts"]
        # The draft with the most checked statements. The first, if they are equal.
        best = max(attempts, key=lambda attempt: len(attempt.review.statements)).review
        return {
            "answer": Answer(
                best.decision,
                best.statements,
                best.problems,
                best.fully_answered and state.get("every_option", True),
                state["passages"],
                sorted(state.get("medications", {})),
                state.get("complete", True),
                self._writer.model,
                sum(attempt.completion.input_tokens for attempt in attempts),
                sum(attempt.completion.output_tokens for attempt in attempts),
                sum((attempt.completion.cost for attempt in attempts), Decimal(0)),
                sum(attempt.completion.duration_ms for attempt in attempts),
            )
        }

    async def _personal(self, state: State) -> State:
        # A person has to help here. Do not pay for text that delays that.
        return {"answer": Answer(Decision.PERSONAL_ADVICE, [], [], False, [], [], True)}

    async def _which_medicine(self, state: State) -> State:
        return {"answer": Answer(Decision.WHICH_MEDICINE, [], [], False, [], [], True)}

    async def _abstain(self, state: State) -> State:
        return {
            "answer": Answer(
                Decision.NOT_IN_LABELS,
                [],
                [],
                False,
                [],
                sorted(state.get("medications", {})),
                state.get("complete", True),
            )
        }
