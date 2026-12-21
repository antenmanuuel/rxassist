# 4. Call the API from the Next.js server, with generated types

Date: 2026-12-21. Status: accepted.

## Context

The browser could call FastAPI directly, or Next.js could call it on the server
and send finished HTML. The two codebases also need to agree on response shapes.

## Decision

Next.js server components call FastAPI. The client module imports `server-only`,
so using it in browser code fails the build. TypeScript types are generated from
FastAPI's OpenAPI document, and both files are committed.

Pages use Cache Components: the fixed parts are prerendered, and live data streams
into a `Suspense` boundary.

## Consequences

- The API address and future credentials stay out of the browser, and no CORS setup
  is needed.
- Renaming an API field breaks the frontend type check instead of a user's page.
- Types describe what the API promises. They do not check responses at run time.
- Someone must regenerate the types after an API change. CI should check this in
  Phase 15.
- Every browser request passes through one more server.
- TypeScript stays on 5.9.3 for now: `openapi-typescript` 7.13.0 requires version 5
  and the Next.js lint rules require a version below 6.1.

## Alternatives

- **Browser calls FastAPI:** one less hop, but needs CORS and exposes the API.
- **Handwritten types:** no tooling, but they drift silently.
