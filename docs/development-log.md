# Development log

## 2026-12-21 (Monday), started 10:35 CST

- Checked current package versions and Python 3.13 support
- Made single live requests to DailyMed, RxNorm and openFDA and recorded what they
  support. Label content is XML only, and older label versions can be downloaded
- Created the repository, project guides, system overview and three decision records
- Built the API service with a health endpoint and typed settings
- Ran the server: `/health` and `/docs` returned 200, shutdown was clean, and an
  invalid environment name stopped startup with exit code 1
- Checks: Ruff clean, mypy strict clean, 4 tests passed
- Fixed: Ruff did not recognize our own packages when sorting imports, so the source
  path was added to its configuration

### Phase 2

- Added PostgreSQL with pgvector, the first migration and a readiness check
- Added the Next.js app with types generated from the API. The `frontend-design` skill
  was used for the page
- Outage test on the running stack: with the database stopped, `/ready` returned 503 and
  `/health` stayed 200. The same API process recovered when the database returned
- Browser check at 1440 and 390 pixels wide: no console errors on load and no sideways
  scrolling. The page was correct with everything up, the database down, the API down,
  and after recovery
- Checks: 6 Python and 7 frontend tests passed; lint, types and production build clean
- Fixed: mypy did not understand settings loaded from the environment until its Pydantic
  plugin was enabled
- Redesigned the landing page after user feedback. It now shows passages from a real
  metformin label (Granules, version 21), checked word for word against the DailyMed XML
- System status moved to `/status`
- Found: that label has no sections 9 or 15, so the Phase 3 parser must not expect all 17

### Phase 3

Built on Monday, December 21, ahead of its planned week. At the user's request, the
commits for this phase are dated in that planned week (December 28 to January 1).

- Moved configuration, database code and migrations into a shared package
- Built the label parser and tried it on 30 real labels: every letter and digit of the
  section text was kept
- Built the DailyMed and RxNorm clients, the tables and the loading command
- Loaded 11 labels in 21 versions: 85 products and 1,254 sections in about 16 seconds,
  most of it deliberate waiting between requests. A second run reported all 21 as
  unchanged and added nothing
- Added the API endpoints and the medication and label pages, checked at 1440 and 390
  pixels wide
- An automated security review found four resource problems in the parser and clients:
  nested tables rendered repeatedly, unlimited nesting, and two ways around the size
  limits. All were fixed, with tests
- Mistake: the commit with those fixes also removed a shared test file too early, so the
  API tests fail at that one commit. The next commit restores it
- Checks: 62 Python and 16 frontend tests passed; lint, types and production build clean

### Redesign

- Redesigned every page after user feedback that the site was bland. Each common question
  now has one color, used on its tile, its marker in the label and the landing page
- Questions are matched to sections by LOINC code, so they also work on older labels
- Added suggestions while typing. The browser asks a Next.js route, not the API
- Label tables are shown as tables. A row with fewer cells than the widest row spans the
  table, because merged cells are not stored and a guess could mislead
- Removed the dark theme at the user's request
- Checked in Chrome at 1440 and 390 pixels wide: no console errors or sideways scrolling
