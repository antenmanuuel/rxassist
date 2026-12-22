# Roadmap

Target: 6 weeks, December 21, 2026 to January 29, 2027. The dates are targets.
A phase is finished when it works, is tested and documented, and can be explained.

| Week | Phase | Deliverable | Status |
|---|---|---|---|
| 1 (Dec 21-25) | 1. Foundation | Repository, guides, architecture, tested API service | Built, review open |
| 1 | 2. Full-stack foundation | Next.js, FastAPI and PostgreSQL running together | Built, review open |
| 2 (Dec 28-Jan 1) | 3. Healthcare data | DailyMed labels parsed, versioned and stored: 11 at first, now 137 with drugstore products | Built, review open |
| 2 | 4. Baseline retrieval | Keyword and semantic baselines on 30 questions | Built, review open |
| 3 (Jan 4-8) | 5. Advanced retrieval | BM25, rank fusion and reranking, benchmarked | Built, review open |
| 3 | 6. Claude integration | Answers with verified citations and cost tracking | Built, review open |
| 3 | 7. MCP | Read-only MCP server sharing the same services | Built, review open |
| 4 (Jan 11-15) | 8. Agentic AI | LangGraph workflow with verification and abstention, with medication and symptom paths | Built, review open ([decision 13](docs/decisions/0013-answer-through-a-bounded-workflow.md)) |
| 4 | 9. Frontend product | Complete the assistant, explorer, viewer and comparison screens; refine the symptom, store and connect pages | Built, review open |
| 4 | 10. Distributed systems | Kafka ingestion of labels and store lists, compared with the synchronous baseline | Not started |
| 5 (Jan 18-22) | 11. Performance | Caching and tuning with before and after results, including symptom and store lookups | Redis cache built ([decision 18](docs/decisions/0018-cache-slow-searches-in-redis.md)); fewer reranked passages and API copies measured ([19](docs/decisions/0019-rerank-fewer-passages.md), [20](docs/decisions/0020-several-copies-of-the-api.md)) |
| 5 | 12. Security and privacy | Limits for each visitor and tests that questions, symptoms and locations are never stored. No accounts ([decision 17](docs/decisions/0017-no-accounts-and-no-question-history.md)) | Limits built ([decision 21](docs/decisions/0021-limit-visitors-at-the-edge.md)); privacy tests next |
| 5 | 13. AI evaluation | 150 or more reviewed questions with reports, including drugstore, symptom and safety questions | Not started |
| 6 (Jan 25-29) | 14. Observability | Tracing, dashboards, load and resilience tests, including the MCP server | Not started |
| 6 | 15. Infrastructure | CI, Kubernetes trial, Terraform, cost estimates, HTTPS and data refresh jobs | Started early for AWS: container images, a one-server setup and automatic checks |
| 6 | 16. Portfolio | Final README, resume bullets, interview prep, demo video with the drugstore and MCP features | Not started |

Simple versions of the screens are added as soon as their data exists: browsing labels
in Phase 3, search in Phase 4 and cited answers in Phase 6. Phase 9 completes the set
and the design.

## Added after Phase 7

Added on 2026-12-21 at the user's request, between Phases 7 and 8:

- Over-the-counter labels: name brands and the CVS, Walgreens and Walmart versions
- Products listed for a symptom, with label warnings and danger signs copied by code
  ([decision 11](docs/decisions/0011-list-products-for-a-symptom.md))
- The closest stores from the reader's location, from our own store list
  ([decision 12](docs/decisions/0012-find-stores-in-our-own-copy.md))
- MCP tools for symptoms and stores, readable tool results, and examples on `/connect`
- Sonnet 5.6 as the default answer model

Added on 2026-12-22 at the user's request, after Phase 9:

- An assistant at `/assistant` that chooses its own tools, with LangChain
  ([decision 16](docs/decisions/0016-let-claude-choose-tools-with-langchain.md))
- New order: Redis caching from Phase 11 comes before Phase 10
- No accounts, and no question history
  ([decision 17](docs/decisions/0017-no-accounts-and-no-question-history.md))

## What this changes in the remaining phases

| Phase | Change |
|---|---|
| 8. Agentic AI | The workflow has a symptom path next to the medication path. Emergency, crisis and "ask first" checks stay fixed rules and run before any model. Danger signs and the dose filter keep applying. Compare it with the current single call on the same questions |
| 9. Frontend product | The symptom, store and connect pages exist. Refine them and add the missing screens |
| 10. Distributed systems | Refreshing the store list can become a job, like label ingestion |
| 11. Performance | Measure and cache symptom results and store lookups. Answers about symptoms are the slowest and most expensive (about 16 seconds and 4 cents with Sonnet) |
| 12. Security and privacy | Symptoms, locations and ZIP codes are sensitive. Limits for each visitor on answers. Test that none of them are logged or stored |
| 13. AI evaluation | Add drugstore and symptom questions and safety cases, such as chest pain, children and pregnancy. Ask a clinician to review the emergency and symptom rules if possible |
| 14. Observability | Load-test the symptom and store endpoints and the MCP server, on our own services only |
| 15. Infrastructure | Browsers share a location only over HTTPS. Plan regular refreshes of labels and stores |
| 16. Portfolio | Show symptoms, nearby stores and MCP in the demo |

## Needs approval first

- Paid Claude API usage (from Phase 6)
- Pushing to GitHub or publishing anything
- Cloud resources or deployment (Phase 15)
