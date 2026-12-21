# 9. Give assistants small read-only tools

Date: 2026-12-21. Status: accepted.

## Context

AI assistants should reach the same evidence as the web app. An assistant chooses its own calls,
so we cannot control the order of the steps as we do for written answers.

## Decision

- A separate program, `services/mcp`, uses the same Python services as the API and holds no
  search or checking logic of its own. A test compares the evidence from both.
- Nine small tools for reading. The assistant writes the answer, so the server makes no paid
  calls.
- A label comes as a table of contents, and the text one section at a time. The longest section
  has 17,000 characters, and a whole label would fill the conversation.
- The assistant starts the server on the same computer (STDIO). HTTP is optional, needs a token
  and accepts connections from this computer only.
- PostgreSQL enforces read-only access, not just our code.

## Consequences

- Every connected assistant starts its own server with its own models, about 380 MB of memory.
  HTTP can share one.
- We cannot make an assistant verify its quotes. The tools and prompts make it easy.
- Version 2 of the SDK is new. Its API differs from most examples online.

## Alternatives

- **One tool that returns a finished answer:** our checks would always run, but each call would
  cost money, and one model would only repeat what another wrote.
- **Calling our HTTP API from the MCP server:** less code to share, but one more program that must
  run, for no gain on one computer.
- **OAuth sign-in now:** right for other users, but there are none yet.
- **FastMCP, the separate package:** popular, but the requirement is the official SDK.
