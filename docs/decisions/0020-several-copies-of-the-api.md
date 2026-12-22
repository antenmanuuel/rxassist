# 20. Run several copies of the API only when needed

Date: 2026-12-22. Status: accepted.

## Context

A single API process is a single point of failure. We also hoped that copies would make searches faster.

## Decision

The API can run as several copies behind nginx. They share PostgreSQL, OpenSearch and Redis, and keep
nothing of their own that a visitor needs. This is off by default (`--profile copies`).

- nginx sends a search to another copy if the first one fails. Searches only read, so doing one twice is
  safe
- Written answers are not repeated once a copy has received them, because each one costs money
- `RXASSIST_WAIT_FOR_MODELS=true` keeps a copy closed until it can answer quickly

## Consequences

- Killing one of three copies under load failed none of 686 searches
- Copies on one computer are not faster, because one already uses every core. They need more computers
- A written answer that is being made by a crashed copy is lost
- nginx itself, PostgreSQL and the single computer are still single points of failure

## Alternatives

- **Kubernetes:** also restarts crashed copies. Tried in Phase 15, too much for one small app now.
- **Several uvicorn workers:** simpler, but gives no way to replace one copy at a time.
