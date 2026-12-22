# 15. Let the website run the MCP tools through the API

Date: 2026-12-22. Status: accepted, chosen by Claude at the user's request.

## Context

The connect page showed recorded calls. Readers could not try a tool without setting up an
assistant first. A browser cannot use our MCP server directly: over STDIO it is a program on the
computer, and over HTTP it needs a secret token and refuses requests from web pages on purpose
([MCP security](../mcp-security.md)).

## Decision

- `POST /api/v1/tools/call` takes a tool name and its arguments. The API opens a real MCP
  connection to the same server code, in memory, and returns the reply
- The server gets its own database connections, on which PostgreSQL refuses every change
- `resolve_medication` does not work there, because it would send what a visitor types to RxNorm.
  The API gives the server no RxNorm client, so there is nothing to call
- All visitors together get 60 calls a minute, and arguments are limited to 4,000 characters
- The form on the page is made from the recorded input schemas. A test fails if they differ
  from the server

## Consequences

- The page shows exactly what an assistant sends and receives
- No token in the browser, no new port and no new JavaScript library
- The API now depends on the MCP package. Both still hold no search logic of their own
- One visitor can use up the shared limit. Limits for each visitor come in Phase 12
  ([decision 17](0017-no-accounts-and-no-question-history.md))

## Alternatives

- **An MCP client in the browser:** needs the token in the page, where anyone can read it, or a
  server that accepts any website.
- **Calling the shared Python functions directly:** shorter, but it would skip the checks, limits and
  texts of the real server, so the page could show something an assistant never sees.
- **The MCP Inspector:** good for developers and listed on the page, but it needs an installation.
