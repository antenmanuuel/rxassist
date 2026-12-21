# 2. Use FastAPI for the backend

Date: 2026-12-21. Status: accepted.

## Context

The project requirements choose Python and FastAPI. This records why that fits.
Most request time will be spent waiting on a database, a search index or Claude,
and the retrieval and model libraries are Python.

## Decision

Use FastAPI with Pydantic models and async request handlers.

## Consequences

- Async handlers let one process serve other requests during I/O waits.
- Type hints drive validation and the OpenAPI document, which can generate a typed
  frontend client.
- Async does not speed up CPU work. Embedding or reranking inside a handler would
  block every other request, so it must run in a thread, a process or a worker.
- One blocking call in an async handler has the same effect, which makes it an
  important thing to look for in review.

## Alternatives

- **Django:** strong admin and ORM, but more than an API-only service needs.
- **Flask:** simple, but validation, OpenAPI and async support need add-ons.
- **Next.js API routes only:** one language, but separate from the Python ML tools.
