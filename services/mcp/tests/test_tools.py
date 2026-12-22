import asyncio
import logging
from functools import partial
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from mcp.types import TextContent
from mcp_data import call, failure, make_searcher, use
from search_data import FIRST, SECOND, label
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from rxassist_api.main import create_app
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.models import Label, LabelCategory, Section
from rxassist_core.stores import replace_stores
from rxassist_mcp.guard import Guard, RateLimiter


def test_every_tool_is_described_and_marked_read_only() -> None:
    tools = use(lambda client: client.list_tools()).tools

    assert {tool.name for tool in tools} == {
        "find_otc_options",
        "find_nearby_stores",
        "search_medications",
        "resolve_medication",
        "get_drug_label",
        "search_drug_documentation",
        "get_label_section",
        "compare_drug_labels",
        "get_label_history",
        "verify_citation",
        "get_source_metadata",
    }
    for tool in tools:
        assert tool.title and tool.description and tool.output_schema
        assert tool.annotations and tool.annotations.read_only_hint
        assert tool.annotations.destructive_hint is False
        assert "context" not in tool.input_schema["properties"]


@pytest.mark.integration
def test_medications_come_with_the_ids_of_their_current_labels(indexed_database: str) -> None:
    found = call("search_medications", name="alpha")

    assert found["total"] == 1
    assert found["items"][0]["name"] == "Alphaine"
    reference = found["items"][0]["labels"][0]
    assert (reference["set_id"], reference["version"]) == (str(FIRST), 2)


@pytest.mark.integration
def test_a_resolved_name_says_which_ingredients_have_labels(indexed_database: str) -> None:
    found = call("resolve_medication", identifier="Brand")

    assert [(i["name"], i["has_labels"]) for i in found["ingredients"]] == [
        ("alphaine", True),
        ("other", False),
    ]


@pytest.mark.integration
def test_a_label_is_an_outline_without_its_text(indexed_database: str) -> None:
    found = call("get_drug_label", set_id=str(FIRST))

    assert found["source"]["version"] == 2 and found["source"]["is_current"]
    assert [section["title"] for section in found["sections"]] == ["WARNINGS", None, "STORAGE"]
    assert "Rash can spread" not in str(found)
    old = call("get_drug_label", set_id=str(FIRST), version=1)
    assert old["source"]["is_current"] is False


@pytest.mark.integration
def test_a_section_comes_with_its_subsections_only(indexed_database: str) -> None:
    found = call("get_label_section", set_id=str(FIRST), position=1)

    assert [section["position"] for section in found["sections"]] == [1, 2]
    assert found["sections"][1]["text"].startswith("May cause a rash.")


@pytest.mark.integration
def test_a_long_section_can_be_read_in_parts(
    indexed_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = call("get_label_section", set_id=str(FIRST), position=2)["sections"][0]
    monkeypatch.setattr("rxassist_mcp.labels.MAX_CHARACTERS", 2000)

    first = call("get_label_section", set_id=str(FIRST), position=2)["sections"][0]
    rest = call("get_label_section", set_id=str(FIRST), position=2, start=first["end_offset"])[
        "sections"
    ][0]

    assert not first["is_complete"] and rest["is_complete"]
    assert first["text"] + rest["text"] == whole["text"]


@pytest.mark.integration
def test_labels_are_compared_side_by_side_and_gaps_are_visible(indexed_database: str) -> None:
    async def add_codes() -> None:
        engine = create_async_engine(indexed_database)
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE sections SET loinc_code = '43685-7' WHERE title = 'WARNINGS'")
            )
        await engine.dispose()

    asyncio.run(add_codes())

    found = call("compare_drug_labels", set_ids=[str(FIRST), str(SECOND)], topic="warnings")

    first, second = found["labels"]
    assert [section["position"] for section in first["sections"]] == [1, 2]
    assert second["source"]["title"] == "Beta" and second["sections"] == []


@pytest.mark.integration
def test_history_lists_the_newest_version_first(indexed_database: str) -> None:
    found = call("get_label_history", set_id=str(FIRST))

    assert [version["version"] for version in found["versions"]] == [2, 1]


@pytest.mark.integration
def test_a_citation_is_checked_against_the_cited_version(indexed_database: str) -> None:
    quote = "May cause  a rash."

    found = call("verify_citation", set_id=str(FIRST), version=2, quote=quote)
    assert found["found"]
    assert found["locations"][0]["section_position"] == 2
    assert found["locations"][0]["text"] == "May cause a rash."

    for arguments in ({"version": 1}, {"version": 2, "position": 3}):
        assert not call("verify_citation", set_id=str(FIRST), quote=quote, **arguments)["found"]
    changed = call("verify_citation", set_id=str(FIRST), version=2, quote="Never causes a rash.")
    assert changed["found"] is False and changed["locations"] == []


@pytest.mark.integration
def test_the_web_api_and_the_tool_find_the_same_evidence(indexed_database: str) -> None:
    question = "Can Alpha cause a rash?"
    with TestClient(create_app()) as api:
        api.app.state.searcher, _ = make_searcher()  # type: ignore[attr-defined]
        from_api = api.post("/api/v1/search", json={"question": question}).json()
    from_tool = call("search_drug_documentation", question=question)

    shared = ("set_id", "version", "section_position", "text", "start_offset", "end_offset")
    assert from_tool["items"]
    assert [[item[key] for key in shared] for item in from_tool["items"]] == [
        [item[key] for key in shared] for item in from_api["items"]
    ]
    assert from_tool["medications"] == from_api["medications"]
    assert from_tool["complete"] is from_api["complete"] is False


@pytest.mark.integration
def test_missing_things_are_explained(indexed_database: str) -> None:
    unknown = str(UUID(int=9))

    assert "search_medications" in failure("get_drug_label", set_id=unknown)
    assert "No such label" in failure("get_label_history", set_id=unknown)
    assert "No such section" in failure("get_label_section", set_id=str(FIRST), position=99)


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("search_medications", {"name": " "}),
        ("search_drug_documentation", {"question": "x" * 301}),
        ("search_drug_documentation", {"question": "rash", "limit": 11}),
        ("get_drug_label", {"set_id": "../etc/passwd"}),
        ("compare_drug_labels", {"set_ids": [str(FIRST)], "topic": "warnings"}),
        ("compare_drug_labels", {"set_ids": [str(FIRST), str(SECOND)], "topic": "price"}),
        ("verify_citation", {"set_id": str(FIRST), "version": 1, "quote": "the"}),
    ],
)
def test_invalid_arguments_are_rejected(name: str, arguments: dict[str, Any]) -> None:
    assert "validation error" in failure(name, **arguments)


def test_a_database_problem_is_reported_without_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        message = failure("search_medications", name="secret-condition")

    assert message.endswith("The label database is not available right now.")
    assert "secret-condition" not in caplog.text


def test_calls_are_limited_in_number_and_time() -> None:
    assert "Too many calls" in failure("search_medications", Guard(RateLimiter(0)), name="alpha")
    assert "too long" in failure(
        "search_medications", Guard(RateLimiter(5), timeout_seconds=0), name="alpha"
    )


def test_the_rate_limit_covers_the_last_minute() -> None:
    now = 0.0
    limiter = RateLimiter(2, clock=lambda: now)

    assert [limiter.allow() for _ in range(3)] == [True, True, False]
    now = 60.0
    assert limiter.allow()


@pytest.mark.integration
def test_the_database_refuses_changes_from_this_server(indexed_database: str) -> None:
    async def change() -> None:
        engine = create_engine(get_settings(), read_only=True)
        async with engine.begin() as connection:
            await connection.execute(text("DELETE FROM chunks"))

    with pytest.raises(DBAPIError, match="read-only transaction"):
        asyncio.run(change())


@pytest.fixture
def pharmacy(indexed_database: str) -> str:
    """One product for headaches, and three stores in two ZIP codes."""

    async def add() -> None:
        engine = create_async_engine(indexed_database)
        product = label(
            UUID(int=77),
            1,
            "Gamma",
            [
                Section(position=1, depth=0, loinc_code="34067-9", text="Relieves headache."),
                Section(position=2, depth=0, loinc_code="50570-1", text="with chest pain"),
            ],
            Label(set_id=UUID(int=77)),
        )
        product.category = LabelCategory.OTC
        async with AsyncSession(engine) as session, session.begin():
            session.add(product)
        places = [("CVS", 40.0, "60001"), ("Walmart", 40.0, "60001"), ("CVS", 40.2, "60002-1234")]
        await replace_stores(
            engine,
            [
                {
                    "chain": chain,
                    "source_id": code,
                    "name": chain,
                    "address": f"1 Main St, Springfield, IL {code}",
                    "phone": None,
                    "website": None,
                    "latitude": latitude,
                    "longitude": -89.0,
                }
                for chain, latitude, code in places
            ],
        )
        await engine.dispose()

    asyncio.run(add())
    return indexed_database


@pytest.mark.integration
def test_products_for_a_symptom_come_with_guidance(pharmacy: str) -> None:
    found = call("find_otc_options", question="I have a headache")

    assert found["need"] == "options" and "doctor" in found["guidance"]
    assert [option["products"][0]["title"] for option in found["options"]] == ["Gamma"]
    assert [sign["text"] for sign in found["danger_signs"]] == ["with chest pain"]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("question", "need", "advice"),
    [
        ("the worst headache of my life", "emergency", "911"),
        ("I want to end my life", "crisis", "988"),
        ("I am pregnant and have a headache", "ask_first", "pharmacist"),
    ],
)
def test_an_assistant_is_told_when_a_person_should_help(
    pharmacy: str, question: str, need: str, advice: str
) -> None:
    found = call("find_otc_options", question=question)
    assert (found["need"], found["options"]) == (need, [])
    assert advice in found["guidance"]


@pytest.mark.integration
def test_stores_are_found_from_a_zip_code(pharmacy: str) -> None:
    def names(**arguments: Any) -> list[tuple[str, float]]:
        stores = call("find_nearby_stores", **arguments)["stores"]
        return sorted((store["chain"], round(store["miles"], 1)) for store in stores)

    assert names(postal_code="60001") == [("CVS", 0.0), ("CVS", 13.8), ("Walmart", 0.0)]
    assert names(postal_code="60002", pharmacies_only=True) == [("CVS", 0.0), ("CVS", 13.8)]
    # No store has this code, so the wider area around it is used.
    assert len(names(postal_code="60099")) == 3
    assert "No stores are known" in failure("find_nearby_stores", postal_code="99999")
    assert failure("find_nearby_stores", postal_code="' OR 1")


@pytest.mark.integration
def test_results_are_readable_text_with_the_same_data(pharmacy: str) -> None:
    async def heartburn(client: Any) -> Any:
        return await client.call_tool("find_otc_options", {"question": "I have a headache"})

    result = use(heartburn)
    [content] = result.content
    assert isinstance(content, TextContent)
    # Text for people, which still holds the IDs that the next call needs.
    assert content.text.startswith("**What to tell the person:**")
    assert "## See a doctor first with any of these\n- with chest pain" in content.text
    assert f"set_id {UUID(int=77)}, version 1" in content.text
    assert not content.text.lstrip().startswith("{")
    assert result.structured_content["options"][0]["products"][0]["title"] == "Gamma"


async def call_tool(client: Any, name: str, arguments: dict[str, Any]) -> Any:
    return await client.call_tool(name, arguments)


@pytest.mark.integration
def test_every_tool_has_a_text_form(indexed_database: str) -> None:
    calls: list[tuple[str, dict[str, Any]]] = [
        ("search_medications", {"name": "alpha"}),
        ("get_drug_label", {"set_id": str(FIRST)}),
        ("get_label_section", {"set_id": str(FIRST), "position": 2}),
        ("get_label_history", {"set_id": str(FIRST)}),
        ("get_source_metadata", {"set_id": str(FIRST)}),
        ("verify_citation", {"set_id": str(FIRST), "version": 2, "quote": "Not in it at all"}),
    ]
    for name, arguments in calls:
        result = use(partial(call_tool, name=name, arguments=arguments))
        assert not result.is_error, result.content
        [content] = result.content
        assert isinstance(content, TextContent) and content.text
        assert not content.text.lstrip().startswith("{"), name
