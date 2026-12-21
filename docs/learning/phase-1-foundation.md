# Phase 1: Foundation

## What happens when you call `/health`

1. **Uvicorn** accepts the connection and turns the HTTP request into Python data.
   It speaks ASGI, the standard interface between Python servers and async apps.
2. **FastAPI** matches `GET /health` to the `health` function.
3. **Dependency injection** sees that the function needs `Settings` and calls
   `get_settings`. The result is cached, so configuration is read once.
4. The function returns a `HealthResponse`. **Pydantic** checks it and FastAPI
   turns it into JSON. The same model generates the API documentation.

If you know Spring: `APIRouter` is like a `@RestController`, `Depends` is like
injection but declared per function, and `Settings` is like
`@ConfigurationProperties`.

## Ideas worth knowing

**Application factory.** `create_app()` builds the app instead of creating it when
the file is imported. Tests can build a fresh app with their own settings.

**Fail fast.** Settings are read while the app is being created. A bad value such
as `RXASSIST_ENVIRONMENT=prod` stops startup with a clear error instead of causing
a confusing failure later.

**Liveness and readiness.** `/health` answers "is the process running?" and must
not check the database. If it did, a database outage would make the orchestrator
restart healthy API processes, which fixes nothing. "Can it serve traffic?" is a
separate `/ready` endpoint, which arrives with the database in Phase 2.

**async.** While one request waits for a database or Claude, the same process can
serve others. It does not make computation faster, and one blocking call in an
async function stalls every request in that process.

**Lockfile.** `pyproject.toml` says which versions are acceptable. `uv.lock` records
the exact ones, so another machine or CI installs the same thing.

**Workspace.** One lockfile covers all Python packages in the repository, so the API
and the later MCP server cannot drift onto different versions of a shared library.

## Interview questions

**Why not start with microservices?** Each one adds network failures, deployment and
consistency work. I had no load to justify that, so I kept module boundaries inside
one service and planned to extract document processing, which has different scaling
needs, once measurements supported it.

**Why should a health check not test the database?** Restarting the API does not fix
the database. Mixing the two turns one outage into two.

**When does async not help?** For CPU-heavy work such as creating embeddings. That
belongs in a thread, a process or a separate worker.
