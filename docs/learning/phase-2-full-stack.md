# Phase 2: Full-stack foundation

## What happens when you open `/status`

1. Next.js immediately sends the fixed part of the page, prepared at build time, with
   "Checking the API and database" where the status goes.
2. On the server, `SystemStatus` calls FastAPI's `/ready`.
3. FastAPI borrows a database connection from the pool and runs one small query.
4. The result streams into the same response and replaces the loading message.

## Ideas worth knowing

**Server and client components.** `SystemStatus` runs only on the server, so its code
and the API address never reach the browser. `CheckAgainButton` handles a click, so it
is a client component. Rule of thumb: server by default, client for interaction.

**Suspense and streaming.** One slow part does not hold up the whole page. The boundary
marks which part may arrive later and what to show until then.

**Liveness and readiness.** With the database stopped, `/health` still returned 200 and
`/ready` returned 503. An orchestrator should stop sending traffic, not restart the API.

**Connection pool.** Opening a database connection is slow, so the API keeps some open
and lends them out. `pool_pre_ping` tests one before use, which is why the API recovered
after a database restart without being restarted itself.

**Migrations.** Each schema change is a script with an upgrade and a downgrade, applied
in order. The database records which one it is on, like Flyway in a Spring project.

**Timeouts.** A database that hangs is worse than one that refuses connections, because
requests pile up. `/ready` gives up after 2 seconds.

**Generated types.** Python models produce the OpenAPI document, which produces the
TypeScript types. If a field is renamed in Python, the frontend stops compiling.

**Static and dynamic pages.** The landing page is the same for everyone, so it is
prepared at build time. `/status` changes, so its live part is made for each request.

## Interview questions

**How do the frontend and backend stay in agreement?** The TypeScript types are generated
from the API's own schema, so a breaking change fails the type check.

**What happens to your app when the database goes down?** The API stays up, `/ready`
returns 503, and the page names the failed part and how to fix it. When the database
returns, the pool replaces its dead connections.

**Why test against a real PostgreSQL?** Extensions and migrations are PostgreSQL
behavior. A mock or SQLite would pass while the real migration fails.
