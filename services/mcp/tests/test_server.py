import json

import pytest
from mcp import Client, MCPError
from mcp.types import TextContent, TextResourceContents
from mcp_data import open_test_app, use
from search_data import FIRST
from starlette.testclient import TestClient

from rxassist_mcp.http import MAX_REQUEST_BYTES, create_http_app
from rxassist_mcp.server import create_server

TOKEN = "t" * 32
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


def read(uri: str) -> dict[str, object]:
    content = use(lambda client: client.read_resource(uri)).contents[0]
    assert isinstance(content, TextResourceContents)
    parsed: dict[str, object] = json.loads(content.text)
    return parsed


@pytest.mark.integration
def test_labels_can_be_read_as_resources(indexed_database: str) -> None:
    assert read("rxassist://medications/12")["name"] == "Alphaine"
    assert "STORAGE" in str(read(f"rxassist://labels/{FIRST}"))
    assert "Keep it dry." in str(read(f"rxassist://labels/{FIRST}/sections/3"))
    assert "Old rash" not in str(read(f"rxassist://labels/{FIRST}/versions/1"))
    assert read(f"rxassist://sources/{FIRST}.1")["is_current"] is False


@pytest.mark.parametrize(
    "uri",
    [
        "rxassist://medications/abc",
        "rxassist://labels/not-an-id",
        f"rxassist://labels/{FIRST}/sections/0",
        f"rxassist://labels/{FIRST}/versions/99999999999",
        f"rxassist://sources/{FIRST}",
        "file:///etc/passwd",
    ],
)
def test_other_addresses_are_refused(uri: str) -> None:
    async def try_to_read(client: Client) -> None:
        with pytest.raises(MCPError):
            await client.read_resource(uri)

    use(try_to_read)


def test_prompts_include_the_request_and_the_rules() -> None:
    assert len(use(lambda client: client.list_prompts()).prompts) == 5

    arguments = {"first": "warfarin", "second": "apixaban", "topic": "interactions"}
    prompt = use(lambda c: c.get_prompt("compare_medication_documentation", arguments))

    content = prompt.messages[0].content
    assert isinstance(content, TextContent)
    assert "warfarin and apixaban say about interactions" in content.text
    assert "verify_citation" in content.text


def post(headers: dict[str, str], content: bytes = json.dumps(INITIALIZE).encode()) -> int:
    app = create_http_app(create_server(open_test_app), TOKEN)
    base = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    with TestClient(app, base_url="http://127.0.0.1:8002") as client:
        status: int = client.post("/mcp", content=content, headers=base | headers).status_code
        return status


def test_http_needs_the_right_token() -> None:
    assert post({"Authorization": f"Bearer {TOKEN}"}) == 200
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}):
        assert post(headers) == 401


def test_http_refuses_other_websites_and_large_requests() -> None:
    allowed = {"Authorization": f"Bearer {TOKEN}"}

    assert post(allowed | {"Host": "attacker.example"}) == 421
    assert post(allowed | {"Origin": "https://attacker.example"}) == 403
    assert post(allowed, b"x" * (MAX_REQUEST_BYTES + 1)) == 413
