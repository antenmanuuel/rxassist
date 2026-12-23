"""Give a LangChain agent the tools of our MCP server.

The official adapter, langchain-mcp-adapters 0.3.2, needs a version of MCP before 2, and our
server uses 2.4. The part we need is small: list the tools, and pass calls on.
"""

import json
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent, Tool

# Left out, because every extra tool costs tokens and is one more way to choose wrong:
NOT_OFFERED = {
    "resolve_medication",  # Would send names to RxNorm
    "verify_citation",  # Our code checks every quote anyway
    "get_source_metadata",  # Every result already names its source
}

# The most text of one result that the model reads. Longer results say that they were cut.
MAX_CHARACTERS = 12_000


async def load_tools(server: MCPServer[Any]) -> list[BaseTool]:
    async with Client(server) as client:
        listed = (await client.list_tools()).tools
    return [_bridge(server, tool) for tool in listed if tool.name not in NOT_OFFERED]


def _bridge(server: MCPServer[Any], tool: Tool) -> BaseTool:
    async def call(**arguments: Any) -> tuple[str, dict[str, Any]]:
        # A connection for each call, inside this process. It takes about 10 ms, and a run
        # that is stopped halfway leaves nothing open.
        async with Client(server) as client:
            result = await client.call_tool(tool.name, arguments)
        text = "".join(item.text for item in result.content if isinstance(item, TextContent))
        if len(text) > MAX_CHARACTERS:
            text = text[:MAX_CHARACTERS] + "\n\n[Cut here. Ask for less, or for one section.]"
        # The model reads the text. The artifact is for our code and is never sent to it.
        return text, {"ok": not result.is_error, "data": result.structured_content}

    return StructuredTool(
        name=tool.name,
        description=tool.description or tool.name,
        args_schema=json.loads(json.dumps(tool.input_schema)),
        coroutine=call,
        response_format="content_and_artifact",
    )
