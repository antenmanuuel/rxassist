# Current progress

Updated: 2026-12-21, afternoon

**Phases 1 to 5** are built and tested; the review with the user is still open. All work
happens on `main`.

## Working

- 11 real labels for 10 medications, with the previous version where one exists (21
  versions), loaded from DailyMed with a command that is safe to repeat
- Medications matched through RxNorm; every stored product has its ingredient
- API for medications, labels, versions and sections
- Search with suggestions while typing, by ingredient or brand name
- Label pages with colored links from eight common questions to the matching section
- Landing page with a fixed example, and a live system status page
- `rxassist-index` prepares labels for search; `rxassist-evaluate` measures the search
- Search page for questions, with links to the exact section. It combines BM25 and meaning,
  reranks the results, and limits them to medications named in the question
- Search by meaning continues when OpenSearch is down, and the page says so
- Two question sets, 53 answerable questions in total. The first five results hold a
  correct section for 51 of them ([results and limits](benchmark-results.md))
- 116 Python tests and 35 frontend tests

## Next

1. Review Phases 1 to 5 with the user, including the 60 questions
2. Phase 6: answers from Claude with verified citations. Needs approval for paid API use

## Open issues

- Claude wrote the 60 questions and their expected sections; the user has not reviewed
  them. The sets are small, so small differences between methods mean little
- DailyMed's rate limit is undocumented as far as we found; we send at most 2 requests
  per second
- Tables are stored as plain rows, so merged cells lose their alignment. The label page
  tells readers to use the original
- The gain from reranking is modest. Review decision 7 with the larger set in Phase 13
- Unknown brand names such as Zoloft and misspelled names do not limit the search
- Stored versions cannot be parsed again by a command yet
- Search always returns its closest passages, even when no label answers the question
- The filter on the medications page puts its text in the web address. Questions and
  suggestions do not. Review this before any deployment (Phase 12)
- A page for a missing label shows "Page not found" but returns status 200, because
  streaming has already started
- Generated API types can go stale until CI checks them (Phase 15)
- No browser end-to-end tests yet; pages were checked by hand with Playwright
