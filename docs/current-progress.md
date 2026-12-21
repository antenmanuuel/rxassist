# Current progress

Updated: 2026-12-21, morning

**Phases 1, 2 and 3** are built and tested; the review with the user is still open.
Phase 3 was built ahead of its planned week. All work happens on `main`.

## Working

- 11 real labels for 10 medications, with the previous version where one exists (21
  versions), loaded from DailyMed with a command that is safe to repeat
- Medications matched through RxNorm; every stored product has its ingredient
- API for medications, labels, versions and sections
- Search with suggestions while typing, by ingredient or brand name
- Label pages with colored links from eight common questions to the matching section
- Landing page with a fixed example, and a live system status page
- 62 Python tests, 24 of them against a real PostgreSQL, and 25 frontend tests

## Next

1. Review Phases 1 to 3 with the user
2. Phase 4: choose how to split sections into passages, write 30 questions with expected
   sections, then compare keyword and semantic search

## Open issues

- DailyMed's rate limit is undocumented as far as we found; we send at most 2 requests
  per second
- Tables are stored as plain rows, so merged cells lose their alignment. The label page
  tells readers to use the original
- Stored versions cannot be parsed again by a command yet
- Search terms appear in the API's access log. Decide how to handle this before any
  deployment (Phase 12)
- A page for a missing label shows "Page not found" but returns status 200, because
  streaming has already started
- Generated API types can go stale until CI checks them (Phase 15)
- No browser end-to-end tests yet; pages were checked by hand with Playwright
