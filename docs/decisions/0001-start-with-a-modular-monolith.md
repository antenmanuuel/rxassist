# 1. Start with a modular monolith

Date: 2026-12-21. Status: accepted.

## Context

The target system has several workloads with different needs: interactive
requests, slow document processing and an MCP server. Starting with a service for
each would add network failures, deployment work and data consistency problems
before there is any load to justify them.

## Decision

Build one FastAPI service with strict internal module boundaries. The MCP server
and background workers will be separate processes that import the same shared
packages instead of calling the API over the network.

Extract a service only when a measurement or a concrete need shows it: different
scaling, isolation of failures, or heavy resource use such as embedding models.

## Consequences

- Simple to run, debug and test, and one transaction can cover related changes.
- Boundaries are kept by discipline and review, not by the network.
- All code using the shared packages must be released together for now.
- Document processing is the most likely first extraction, in Phase 10.

## Alternatives

- **Microservices from the start:** independent scaling, but costs that are not
  justified yet.
- **One module without boundaries:** fastest today, hard to split later.
