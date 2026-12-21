import asyncio
import logging
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from mcp_data import call, failure, make_searcher, use
from search_data import FIRST, SECOND
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from rxassist_api.main import create_app
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_mcp.guard import Guard, RateLimiter


def test_every_tool_is_described_and_marked_read_only() -> None:
    tools = use(lambda client: client.list_tools()).tools

    assert {tool.name for tool in tools} == {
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
