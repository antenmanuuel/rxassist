"""Try the MCP tools from the website, without an assistant."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Request
from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent
from pydantic import AfterValidator, BaseModel, Field

from rxassist_core.config import Settings
from rxassist_core.database import create_engine
from rxassist_core.retrieval.search import Searcher
from rxassist_mcp.context import App
from rxassist_mcp.server import create_server

router = APIRouter(prefix="/api/v1", tags=["tools"])

# The largest useful input is a quote of 2,000 characters.
MAX_ARGUMENTS = 4000


@asynccontextmanager
async def open_tools(settings: Settings, searcher: Searcher) -> AsyncIterator[MCPServer[App]]:
    """The same server that assistants use, on connections that cannot change data."""
    engine = create_engine(settings, read_only=True)

    @asynccontextmanager
    async def open_app() -> AsyncIterator[App]:
        # Opened for every call, so it only passes on what is already running.
        yield App(engine, searcher, rxnorm=None)

    try:
        yield create_server(open_app)
    finally:
        await engine.dispose()


def _small(arguments: dict[str, Any]) -> dict[str, Any]:
    if len(json.dumps(arguments)) > MAX_ARGUMENTS:
        raise ValueError(f"Send at most {MAX_ARGUMENTS} characters")
    return arguments


class ToolCall(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    arguments: Annotated[dict[str, Any], AfterValidator(_small)] = {}


class ToolReply(BaseModel):
    is_error: bool = Field(description="The tool refused or failed, and the text says why")
    text: str = Field(description="What a person and an assistant read")
    data: dict[str, Any] | None = Field(description="The same result for programs")


# POST keeps symptoms and ZIP codes out of addresses and logs.
@router.post("/tools/call", summary="Call a tool of the MCP server")
async def call_tool(call: ToolCall, request: Request) -> ToolReply:
    # A real protocol connection inside this process, so nothing is added to the network.
    async with Client(request.app.state.tools) as client:
        result = await client.call_tool(call.name, call.arguments)
    return ToolReply(
        is_error=bool(result.is_error),
        text="".join(item.text for item in result.content if isinstance(item, TextContent)),
        data=result.structured_content,
    )
