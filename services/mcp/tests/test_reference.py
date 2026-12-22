"""The connect page describes the server from a recorded file. It must still match."""

import json
from pathlib import Path

from capture_mcp_examples import describe_inputs
from mcp_data import use

REFERENCE = json.loads(
    (Path(__file__).parents[3] / "frontend/src/lib/mcp-reference.json").read_text()
)


def test_the_connect_page_lists_what_the_server_offers() -> None:
    """If this fails, run scripts/capture_mcp_examples.py again."""
    tools = use(lambda client: client.list_tools()).tools
    prompts = use(lambda client: client.list_prompts()).prompts
    templates = use(lambda client: client.list_resource_templates()).resource_templates

    assert {tool.name: describe_inputs(tool.input_schema) for tool in tools} == {
        tool["name"]: tool["inputs"] for tool in REFERENCE["tools"]
    }
    assert {prompt.name: [item.name for item in prompt.arguments or []] for prompt in prompts} == {
        prompt["name"]: prompt["arguments"] for prompt in REFERENCE["prompts"]
    }
    assert [item.uri_template for item in templates] == [
        item["address"] for item in REFERENCE["resources"]
    ]
