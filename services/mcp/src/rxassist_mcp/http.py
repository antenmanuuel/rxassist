"""Serve the same tools over HTTP, to callers that know the access token."""

import secrets

import uvicorn
from mcp.server.mcpserver import MCPServer
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from rxassist_mcp.context import App

# Tool arguments are short. The largest is a quote of 2,000 characters.
MAX_REQUEST_BYTES = 64 * 1024
MAX_SESSIONS = 50


class RequireToken:
    """Refuses every request without the right bearer token."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            given = Headers(scope=scope).get("authorization", "").encode()
            # Takes the same time wherever the first difference is.
            if not secrets.compare_digest(given, self._expected):
                response = JSONResponse(
                    {"detail": "Access token missing or wrong"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)


def create_http_app(server: MCPServer[App], token: str) -> ASGIApp:
    # The SDK also refuses other host names, so that web pages cannot reach the server.
    app = server.streamable_http_app(
        max_request_body_size=MAX_REQUEST_BYTES, max_sessions=MAX_SESSIONS
    )
    return RequireToken(app, token)


def serve(server: MCPServer[App], token: str, port: int) -> None:
    # This computer only. Other computers need HTTPS and sign-in first.
    uvicorn.run(create_http_app(server, token), host="127.0.0.1", port=port, access_log=False)
