import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from mcp_data import call as call_directly
from search_data import FIRST

from rxassist_api.main import create_app
from rxassist_api.tools import MAX_ARGUMENTS
from rxassist_mcp.guard import CALLS_PER_MINUTE


def call(client: TestClient, name: str, /, **arguments: Any) -> dict[str, Any]:
    response = client.post("/api/v1/tools/call", json={"name": name, "arguments": arguments})
    assert response.status_code == 200, response.text
    reply: dict[str, Any] = response.json()
    return reply


@pytest.mark.integration
def test_a_tool_returns_what_an_assistant_gets(indexed_database: str) -> None:
    with TestClient(create_app()) as client:
        reply = call(client, "get_label_section", set_id=str(FIRST), position=3)

    assert reply["is_error"] is False
    assert "Keep it dry." in reply["text"]
    assert reply["data"] == call_directly("get_label_section", set_id=str(FIRST), position=3)


def test_mistakes_are_explained_instead_of_failing() -> None:
    with TestClient(create_app()) as client:
        assert call(client, "no_such_tool")["text"] == "Unknown tool: no_such_tool"
        wrong = call(client, "find_nearby_stores", postal_code="606")
        assert wrong["is_error"] and "postal_code" in wrong["text"]
        # The test settings point to a database that cannot be reached.
        offline = call(client, "search_medications", name="alpha")
        assert offline["is_error"] and "not available right now" in offline["text"]


def test_names_never_leave_for_rxnorm() -> None:
    with TestClient(create_app()) as client:
        reply = call(client, "resolve_medication", identifier="Brand")
    assert reply["is_error"]
    assert "does not send names to RxNorm" in reply["text"]


def test_input_has_a_size_limit_and_calls_have_a_rate_limit() -> None:
    with TestClient(create_app()) as client:
        big = {"name": "find_otc_options", "arguments": {"question": "x" * MAX_ARGUMENTS}}
        assert client.post("/api/v1/tools/call", json=big).status_code == 422

        # One limit for all visitors, across connections.
        for _ in range(CALLS_PER_MINUTE):
            assert (
                "Too many calls" not in call(client, "resolve_medication", identifier="a")["text"]
            )
        assert "Too many calls" in call(client, "resolve_medication", identifier="a")["text"]


def test_what_people_type_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="rxassist_mcp")
    caplog.set_level(logging.INFO)
    with TestClient(create_app()) as client:
        call(client, "find_otc_options", question="secret rash")
        call(client, "find_otc_options", question="secret rash", more="secret rash")
    assert "secret rash" not in caplog.text
