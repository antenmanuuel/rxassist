# Roadmap

Target: 6 weeks, December 21, 2026 to January 29, 2027. The dates are targets.
A phase is finished when it works, is tested and documented, and can be explained.

| Week | Phase | Deliverable | Status |
|---|---|---|---|
| 1 (Dec 21-25) | 1. Foundation | Repository, guides, architecture, tested API service | Built, review open |
| 1 | 2. Full-stack foundation | Next.js, FastAPI and PostgreSQL running together | Built, review open |
| 2 (Dec 28-Jan 1) | 3. Healthcare data | About 10 DailyMed labels parsed, versioned and stored | Built, review open |
| 2 | 4. Baseline retrieval | Keyword and semantic baselines on 30 questions | Built, review open |
| 3 (Jan 4-8) | 5. Advanced retrieval | BM25, rank fusion and reranking, benchmarked | Built, review open |
| 3 | 6. Claude integration | Answers with verified citations and cost tracking | Built, review open |
| 3 | 7. MCP | Read-only MCP server sharing the same services | Built, review open |
| 4 (Jan 11-15) | 8. Agentic AI | LangGraph workflow with verification and abstention | Not started |
| 4 | 9. Frontend product | Assistant, explorer, viewer and comparison screens | Not started |
| 4 | 10. Distributed systems | Kafka ingestion compared with the synchronous baseline | Not started |
| 5 (Jan 18-22) | 11. Performance | Caching and tuning with before and after results | Not started |
| 5 | 12. Authentication and privacy | Sign-in, authorization and privacy controls | Not started |
| 5 | 13. AI evaluation | 150 or more reviewed questions with reports | Not started |
| 6 (Jan 25-29) | 14. Observability | Tracing, dashboards, load and resilience tests | Not started |
| 6 | 15. Infrastructure | CI, Kubernetes trial, Terraform, cost estimates | Not started |
| 6 | 16. Portfolio | Final README, resume bullets, interview prep, demo video | Not started |

Simple versions of the screens are added as soon as their data exists: browsing labels
in Phase 3, search in Phase 4 and cited answers in Phase 6. Phase 9 completes the set
and the design.

## Needs approval first

- Paid Claude API usage (from Phase 6)
- Pushing to GitHub or publishing anything
- Cloud resources or deployment (Phase 15)
