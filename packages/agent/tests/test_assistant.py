"""The real loop, tools and database, with a scripted model instead of a real one."""

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import anthropic
import httpx2
import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from mcp_data import open_test_app
from pydantic import PrivateAttr
from search_data import FIRST, SECOND, add_indexed_labels
from test_answers import add_headache_product

from rxassist_agent.assistant import (
    MAX_MODEL_CALLS,
    MAX_TOOL_CALLS,
    Assistant,
    AssistantAnswer,
    ToolFinished,
    ToolStarted,
)
from rxassist_agent.evaluation import Question, compare_tools
from rxassist_agent.tools import NOT_OFFERED, load_tools
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.generation.answers import Decision, Problem
from rxassist_core.generation.spending import SpendingLimitError
from rxassist_core.generation.writer import (
    ModelRefusedError,
    UnusableOutputError,
    was_never_billed,
)
from rxassist_core.symptoms import Need
from rxassist_mcp.server import create_server

STORAGE: dict[str, Any] = {
    "name": "get_label_section",
    "args": {"set_id": str(FIRST), "position": 3},
}


class ScriptedModel(BaseChatModel):
    """Gives the next reply of a script, and keeps what it was sent."""

    replies: list[AIMessage]
    _seen: list[list[BaseMessage]] = PrivateAttr(default_factory=list)
    _settings: list[dict[str, Any]] = PrivateAttr(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Sequence[Any], **settings: Any) -> Any:
        self._settings.append(settings)
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply = self.replies[min(len(self._seen), len(self.replies) - 1)]
        self._seen.append(list(messages))
        # A new object, because LangChain sets IDs on what it gets.
        return ChatResult(generations=[ChatGeneration(message=reply.model_copy(deep=True))])


def reply(content: str = "", *calls: dict[str, Any], stop: str | None = None) -> AIMessage:
    return AIMessage(
        content=content,
        tool_calls=[
            {**call, "id": f"{call['name']}-{number}", "type": "tool_call"}
            for number, call in enumerate(calls)
        ],
        usage_metadata={"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100},
        response_metadata={"normalized_finish_reason": stop or ("tool_call" if calls else "stop")},
    )


def report(
    *statements: tuple[str, str, str], decision: str = "answer", fully_answered: bool = True
) -> AIMessage:
    return reply(
        json.dumps(
            {
                "decision": decision,
                "statements": [
                    {"text": text, "citations": [{"quote": quote, "set_id": set_id}]}
                    for text, quote, set_id in statements
                ],
                "fully_answered": fully_answered,
            }
        )
    )


def ask(question: str, *replies: AIMessage) -> tuple[list[Any], ScriptedModel]:
    model = ScriptedModel(replies=list(replies))

    async def go() -> list[Any]:
        engine = create_engine(get_settings())
        try:
            assistant = Assistant(engine, create_server(open_test_app), get_settings(), model)
            return [event async for event in assistant.answer(question)]
        finally:
            await engine.dispose()

    return asyncio.run(go()), model


def test_only_useful_tools_are_offered() -> None:
    tools = {tool.name: tool for tool in asyncio.run(load_tools(create_server(open_test_app)))}

    assert len(tools) == 8
    assert not NOT_OFFERED & tools.keys()
    assert "do not guess it" in tools["find_nearby_stores"].description


@pytest.mark.integration
def test_the_model_chooses_a_tool_and_real_quotes_are_shown(indexed_database: str) -> None:
    events, model = ask(
        "How do I store Alpha?",
        reply("", STORAGE),
        report(
            ("Alpha has to stay dry.", "Keep it dry.", str(FIRST)),
            ("Alpha is kept cold.", "Keep it in the refrigerator.", str(FIRST)),
            ("Beta too.", "Keep it dry.", str(SECOND)),
        ),
    )

    started, finished, result = events
    assert started == ToolStarted("get_label_section-0", "get_label_section", STORAGE["args"])
    assert finished == ToolFinished("get_label_section-0", ok=True)
    assert isinstance(result, AssistantAnswer)
    assert [item.text for item in result.answer.statements] == ["Alpha has to stay dry."]
    assert result.answer.problems == [Problem.QUOTE_NOT_FOUND, Problem.UNKNOWN_SOURCE]
    [citation] = result.answer.statements[0].citations
    passage = result.answer.passages[citation.passage]
    assert (passage.set_id, passage.section_position, passage.headings) == (FIRST, 3, "STORAGE")
    # Claude read the tool's text, and the two calls are in the ledger at their real cost.
    tool_message = model._seen[1][-1]
    assert isinstance(tool_message, ToolMessage) and "Keep it dry." in str(tool_message.content)
    assert result.answer.input_tokens == 2000
    assert float(result.answer.cost) == pytest.approx(2 * (1000 * 2 + 100 * 10) / 1e6)


@pytest.mark.integration
def test_a_failed_tool_is_reported_and_the_model_can_go_on(indexed_database: str) -> None:
    events, model = ask(
        "How do I store Alpha?",
        reply("", {"name": "get_label_section", "args": {"set_id": "nonsense", "position": 1}}),
        report(decision="not_in_labels", fully_answered=False),
    )

    assert events[1] == ToolFinished("get_label_section-0", ok=False)
    assert "set_id" in str(model._seen[1][-1].content)
    assert events[-1].answer.decision is Decision.NOT_IN_LABELS


@pytest.mark.integration
def test_an_emergency_never_reaches_the_model(database: str) -> None:
    events, model = ask("I have chest pain, what can I take?", report())

    [result] = events
    assert result.need is Need.EMERGENCY
    assert result.answer.decision is Decision.PERSONAL_ADVICE
    assert model._seen == []


@pytest.mark.integration
def test_an_amount_without_a_medicine_never_reaches_the_model(indexed_database: str) -> None:
    events, model = ask("How many can I take?", report())

    [result] = events
    assert result.need is Need.WHICH_MEDICINE
    assert result.answer.decision is Decision.WHICH_MEDICINE
    assert model._seen == []


@pytest.mark.integration
def test_a_danger_comes_before_the_question_for_a_name(indexed_database: str) -> None:
    crisis, _ = ask("How many pills would it take to kill myself?", report())
    child, _ = ask("My 3 year old has a fever, how much can I give?", report())

    assert crisis[-1].need is Need.CRISIS
    assert child[-1].need is Need.ASK_FIRST


@pytest.mark.integration
def test_a_warning_from_the_symptom_tool_stops_the_run(indexed_database: str) -> None:
    pregnant = {"name": "find_otc_options", "args": {"question": "headache while pregnant"}}
    events, model = ask(
        "What do labels say about rashes?",
        reply("", pregnant),
        report(("Shown anyway.", "Keep it dry.", str(FIRST))),
    )

    assert events[-1].need is Need.ASK_FIRST
    assert events[-1].answer.statements == []
    assert len(model._seen) == 1


@pytest.mark.integration
def test_amounts_are_removed_for_a_symptom_whatever_tool_is_chosen(database: str) -> None:
    async def add() -> None:
        engine = create_engine(get_settings())
        await add_headache_product(engine)
        await add_indexed_labels(engine)
        await engine.dispose()

    asyncio.run(add())
    events, _ = ask(
        "What can I take for a headache?",
        reply("", STORAGE),
        report(("Take two tablets and keep it dry.", "Keep it dry.", str(FIRST))),
    )

    assert events[-1].answer.statements == []
    assert events[-1].answer.problems == [Problem.AMOUNT]


@pytest.mark.parametrize(("status", "free"), [(200, False), (400, True), (504, False), (529, True)])
def test_a_reply_that_breaks_off_keeps_its_reservation(status: int, free: bool) -> None:
    response = httpx2.Response(status, request=httpx2.Request("POST", "https://example.test"))
    error = anthropic.APIStatusError("broken", response=response, body=None)

    assert was_never_billed(error) is free


@pytest.mark.integration
def test_the_loop_ends_even_if_the_model_never_stops(indexed_database: str) -> None:
    with pytest.raises(UnusableOutputError):
        ask("How do I store Alpha?", reply("", *[STORAGE] * 3))


@pytest.mark.integration
def test_the_last_call_has_to_answer_and_extra_tool_calls_are_refused(
    indexed_database: str,
) -> None:
    events, model = ask(
        "How do I store Alpha?",
        *[reply("", *[STORAGE] * 3)] * (MAX_MODEL_CALLS - 1),
        report(("Alpha has to stay dry.", "Keep it dry.", str(FIRST))),
    )

    assert events[-1].answer.statements
    assert [item.get("tool_choice") for item in model._settings] == [None] * (
        MAX_MODEL_CALLS - 1
    ) + [{"type": "none"}]
    assert sum(event.ok for event in events if isinstance(event, ToolFinished)) <= MAX_TOOL_CALLS


@pytest.mark.integration
def test_no_call_is_made_beyond_the_spending_limit(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RXASSIST_MONTHLY_SPENDING_LIMIT_USD", "0.01")
    get_settings.cache_clear()

    with pytest.raises(SpendingLimitError):
        ask("How do I store Alpha?", report())


@pytest.mark.integration
def test_a_refusal_is_not_shown_as_an_answer(indexed_database: str) -> None:
    with pytest.raises(ModelRefusedError):
        ask("How do I store Alpha?", reply("No.", stop="refusal"))


def test_tools_are_wrong_only_if_the_question_does_not_allow_them() -> None:
    question = Question(
        id="a", question="?", tools=["one", "two"], also_fine=["three"], decision="answer"
    )

    assert compare_tools(question, ["two", "one", "three"]) == ([], [])
    assert compare_tools(question, ["one", "four", "four"]) == (["two"], ["four"])
