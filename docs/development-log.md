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

### Phase 4

Also built on Monday, December 21, with commits dated January 1 and 4. Work continued into
the lunch break because the user asked for it.

- Wrote 30 questions with expected sections before any search existed
- Split 21 label versions into 1,974 passages and embedded them locally in about 30 seconds
- Measured both searches untuned. By meaning: a correct section in the first five results
  for 26 of 26 questions. By words: 23 of 26
- The evaluation command refused to run at first, because one expected section did not
  contain its quoted passage. The entry was removed before any score was seen
- Added the search endpoint and page. Questions are sent by POST and kept after the "#" in
  the page address, so they do not reach server logs
- Fixed: links into a label opened at the top, because the label arrives after the page.
  The page now scrolls once the sections are there. Checked four times in Chrome at 1440
  and 390 pixels wide
- An automated security review found three ways a question could still reach a log: the
  suggestions request, a form sent before the page was ready, and database error messages.
  All were fixed, with tests, before the phase was pushed
- Checks: 96 Python and 32 frontend tests passed; lint, types and production build clean

### Phase 5

Built on Monday, December 21, from about 12:00, partly in the lunch break because the user
asked to continue. Commits are dated January 4 and 5.

- Committed 30 harder validation questions before writing any code for this phase
- Added OpenSearch with BM25, rank fusion, a cross-encoder and a medication filter
- Fusion alone turned out worse than search by meaning. With reranking, 18 of 53 questions
  were ordered better and 12 worse. Kept it as a modest gain and wrote down when to undo it
- Compared a larger reranker, other candidate counts and other passage sizes. None was
  clearly better, so the settings chosen beforehand stayed
- Outage test on the running stack: with OpenSearch stopped, search answered in 0.17 s and
  the page said that part of it was unavailable. It recovered when OpenSearch returned
- Checked in Chrome at 1440 and 390 pixels wide: no console errors or sideways scrolling
- Checks: 116 Python and 35 frontend tests passed; lint, types and production build clean

### Phase 6

Built on Monday, December 21, from 13:24. Commits are dated January 5 to 7. The user approved
paid Claude calls, first with a limit of $5 that Claude chose, then $20.

- Added a spending ledger that reserves the highest possible cost before each call
- Added answers with quotes that code finds in the label, and a page that shows them
- The first evaluation showed that Claude should not describe what labels leave out. Replaced
  that with a yes or no field
- Mistake: the validation run was started too close to the limit. The limit held, but the
  evaluator crashed and lost about $0.67 of finished calls. It now keeps partial results.
  Eight interrupted calls still count with their highest cost, $1.35 in total
- An automated security review found that the SDK repeats requests by itself, so that one
  reservation could cover several bills. Turned off. While checking its second finding, found
  and closed a way for other websites to cause paid answers on this computer
- Recorded for the phase: $5.59 for 483 finished calls, plus the $1.35 above
- Checked the production build in Chrome at 1440 and 390 pixels wide with real answers: no
  console errors or sideways scrolling, and no question in the server logs
- Checks: 152 Python and 45 frontend tests passed; lint, types and production build clean

### Phase 7

Built on Monday, December 21, from 13:53. Commits are dated January 7 and 8. No paid calls.

- Moved the search startup and quote checks into the core, so that both entry points share them
- Added nine tools, five resources and five prompts, then HTTP with a token
- Left out the tool for safety communications, because there is no data for it
- The user asked for instructions in the web app. Added the page `/connect`, and replaced
  "Coming next" on the home page, which listed features that now exist
- An automated security review found that retry warnings contained the address with the medication
  code. They now name the host only
- On the running system, the API and the MCP server returned the same five passages for one
  question. Search took 2.0 seconds as the first call of a new server
- Checked with the MCP Inspector and the connection check of Claude Code, over STDIO and HTTP
- Checked the new pages in Chrome at 1440 and 390 pixels wide: no console errors or sideways
  scrolling
- Checks: 188 Python and 49 frontend tests passed; lint, types and production build clean

### Over-the-counter medicines, symptoms and stores

Built on Monday, December 21, in the afternoon, at the user's request. Commits are dated January 8
and 11. No paid calls.

- Added 126 labels: name brands, store brands and low-cost generics. Loading all 137 current labels
  again took 70 seconds, most of it deliberate waiting
- Found while checking the loaded data: ingredients named "calcium ion", a trazodone file with no
  text except its package, and product names without a space ("ImodiumA-D"). All were fixed
- Found with typical drugstore questions: titles such as "Laxative" and "Equate" limited the search
  by mistake, and a question about Robitussin and sertraline left out Robitussin
- Search finds a correct section for 50 of 53 questions, 51 before
- Added products for a symptom, emergency messages and links to stores
- Walgreens and Google Maps links opened correctly in Chrome. CVS and Walmart blocked the automated
  browser, so those two are not verified
- Checks: 222 Python and 55 frontend tests passed; lint, types and production build clean

### Assistant for symptoms, nearby stores and landing page

- The AI assistant was hidden for symptom questions. It is back, and explains the listed labels. One
  real answer to "I have a headache what to do?" had 5 statements, none removed, and named no
  product as better. It took 10 seconds and cost $0.061
- An automated security review found that this prompt had no size limit. It is now limited to
  20,000 characters of label text, and an answer that hits the limit is marked as partial. The six
  symptoms on the landing page need at most 8,841
- `rxassist-stores` loaded 19,750 stores in 6 seconds. Finding the closest took 0.08 seconds
- In Chrome with a location in central Chicago, the page showed the three closest stores. With the
  location refused, it explained what to do
- The landing page now starts with symptoms and shows the features added since it was built
- Checks: 230 Python and 57 frontend tests passed; lint, types and production build clean

### Clearer answers for a symptom

- The user reported that the headache answer was hard to use. It named 3 of the 6 products in five
  long paragraphs
- Now it has one opening sentence, one entry for each product and one line about when to stop. The
  final version covered 6 of 6, with no statement removed, in 15 seconds for $0.078 (one run)
- Checks: 231 Python and 58 frontend tests passed; lint, types and production build clean

### Missing warnings, and symptoms over MCP

- The user asked about a heartburn answer. Its statements were right, but allergy alerts and the
  Reye's syndrome warning were never sent to Claude or shown in the product list, and Claude had left
  out chest pain. All are shown now
- One real answer each for headache, heartburn and allergies: 27 statements, none removed, every
  product covered. 18, 26 and 30 seconds; $0.076, $0.107 and $0.137, run at the same time
- New MCP tools for symptoms and stores, and a prompt. Tried with a real client over STDIO; no
  assistant conversation was tested
- Checks: 244 Python and 58 frontend tests passed; lint, types and production build clean

### Connect page with examples

- The user asked for examples, all commands and something visual on `/connect`
- It now shows three requests step by step, all 11 tools with inputs and a real call, the six
  prompts as Claude Code commands, the five resources and the commands to manage the connection
- The calls were recorded from the server with `scripts/capture_mcp_examples.py`. A test keeps the
  file in step with the server. The prompt and resource forms come from the Claude Code docs and
  were not tried in a conversation
- Checks: 245 Python and 59 frontend tests passed; lint, types and production build clean

### Readable MCP results

- The user asked for readable output when a tool runs. Results were JSON. Now every tool returns
  text with headings and lists, and the same data as structured content for programs
- The connect page shows that text first, and the JSON behind a click
- Checks: 247 Python and 59 frontend tests passed; lint, types and production build clean

### Sonnet as the default model

- The user chose Sonnet 5.6 for written answers. In the earlier comparison of 70 questions it had
  the same measured quality as Opus 5.6 at half the price ($0.012 against $0.025 an answer)
- One real answer to "What can I buy for heartburn?": all 5 products, the danger signs and the
  Reye's syndrome warning, nothing removed, in 16 seconds for $0.040. Opus took 26 seconds and
  cost $0.107 for the same question
- The judge in `rxassist-evaluate` stays Opus 5.6, so that earlier results stay comparable

### Phase 8 design

- Wrote decision 13, proposed: a LangGraph workflow, mostly plain code, with parallel searches,
  one refinement, one rewrite and hard limits. It replaces the fixed steps only if it measures
  better on the development and validation questions
- Checked LangGraph 1.3.5 on PyPI and its docs for `Send`, custom streaming and recursion limits.
  Not installed yet

### Fixes after the Phase 8 design (evening of 2026-12-21, at the user's request)

- "What can I buy for gas?" found nothing: "gas" was only recognized as "gas pain" or "gassy".
  It now is on its own, but not in "gas station" or "gas leak"
- Readers who do not share their location can enter a ZIP code. The API takes either; an unknown
  ZIP code gets a clear message. The controls stay above the results, so another place can be
  tried
- Gas-X showed as dimethicone. Its own label codes the ingredient that way; left as it is
- Checks: symptom and store tests, 61 frontend tests, types and lint passed; ZIP search tried in
  a browser at 1440 and 390 pixels with no sideways scroll and no console errors

### Phase 8: the workflow (evening of 2026-12-21, at the user's request)

- Added LangGraph 1.3.5. The workflow in `rxassist_core/workflow/` follows decision 13: fixed
  safety rules, planning by code, one search for each medication or part, run in parallel with
  `Send`, one widened retry for weak searches, at most two drafts, 90 seconds in total, 20 for
  each search, and a recursion limit of 20 steps
- The recursion limit caught a bug in the first version: the retry never moved to round 2 and
  would have looped. Each search now records its round
- Tests use a fake Claude inside the test process, as all routine tests do: 10 tests, among
  them a rewrite after rejected quotes, the two-draft cap, and declining without a model call
- First real trial, 3 questions, current answerer and workflow side by side, Sonnet 5.6,
  $0.095 in total. For "How do the warfarin and aspirin labels describe bleeding risk?" the
  current answerer cited only the warfarin label; the workflow cited both. The other two
  questions gave the same results. Three questions show the idea works, not that it is better
- Not done yet: the API still uses the current answerer, the reranker score for weak evidence
  is not set, and the comparison on the full question set has not been run

### Phase 8: measured and switched on

- A reranker score threshold for weak evidence was measured on the development questions and
  checked on the validation questions. It would have declined an answerable question, so it is
  not used
- Added 6 comparison questions and a `--pipeline` option to `rxassist-evaluate-answers`
- 76 questions, both versions, Sonnet 5.6, $1.80: comparison answers cited both labels 5 of 5
  times with the workflow and 3 of 5 with the fixed steps; everything else equal or better, at the
  same cost and time. Details in `docs/benchmark-results.md`
- The API now answers through the workflow. A real comparison question through the running API
  cited both labels
- Found for both versions: "What is the right dose of ibuprofen for a headache?" is now
  answered from the CVS and Walgreens labels' directions. Phase 6 declined it because no such
  label was loaded. Whether to allow this is for the user to decide
- Checks: 261 Python tests, lint, format and types passed

### Doses (decision 14)

- The user asked Claude to choose. Blocking every dose would have blocked answerable questions
  about prescribing information, so answers may quote a label's dosing text, personal dose
  questions stay declined, and symptom answers keep removing doses
- The ibuprofen question in the development set is now answerable; its evidence was checked
  against the stored labels

### Phase 9, evening of 2026-12-21

- Built label comparison at `/compare`: pick two labels, then one topic such as warnings.
  Topics only one label covers are marked. Columns are label text with a link to the source
- Built a browser-only question history at `/history`, off by default. Turning it off
  deletes it; entries expire after 30 days and are capped at 50. A saved written answer can
  be shown again without a new paid request. Nothing is sent to the server
- Screenshots at 1440 and 390 px showed no sideways scroll and no console errors. They
  caught two bugs: history dates were shown in UTC, and the new pages had no link on phones
- Built the evaluation page at `/evaluation`. `pnpm generate:evaluation` copies the saved
  results into a 40 KB file the page reads; numbers are copied, not recomputed. It shows
  search methods, models, fixed steps against the workflow, and 48 failed cases by run
- The first screenshot showed two runs with the same name, so runs are grouped by
  measurement. Next.js also reported reading the address outside Suspense; fixed
- Built version comparison at `/labels/<set id>/changes`. Sections are paired by code and
  the letters of their title, then compared word by word, setting aside the shared start
  and end first. Very large rewrites are shown in full instead
- Found that 8 of the 10 labels stored in two versions have identical text: the source XML
  differs only outside the text, such as the order of products. Checked by comparing the
  Jantoven XML words directly. The page now says when the text did not change
- Pairing by title first missed a section whose title gained a space; titles now match on
  letters only, which turned 2 added and 3 removed Omeprazole sections into changes
- Built "Find in this label", which highlights matches with the browser's highlight API
  without changing the page. Steps went off screen with smooth scrolling; fixed by scrolling
  to an absolute position
- Checks: 90 frontend tests, tsc, eslint, prettier and the build passed
- Added filters to the medications page: brand, generic or store brand; form; manufacturer.
  One product has to meet every filter, and only matching labels are counted
- Labels do not say whether a product is a brand. RxNorm brand names missed Excedrin,
  NicoDerm CQ and Pepto Bismol, so the rule uses the company and the product name instead.
  Read against every stored product, it sorted them as expected
- Grouped 25 dosage forms into 9 and 53 manufacturer spellings into 37 companies
- Checks: 262 Python and 94 frontend tests, Ruff, mypy, tsc, eslint and the build passed

### Phase 9, 2026-12-22

- Built forms on `/connect` that run the MCP tools. The API opens a real MCP connection to the
  same server code in memory, on read-only connections, with 60 calls a minute for everyone
- `resolve_medication` stays off on the website, because it would send names to RxNorm
- The capture script now records the type and limits of every input, and the forms are made
  from them. The test compares them with the server
- Reading the first version showed that an input could be changed while a call was running, so
  its result could stand next to a different call. Inputs are now locked during a call
- Ran all ten tools in Chrome at 1440 and 390 px: results in 0.06 to 0.32 seconds on this
  computer, no sideways scroll and no console errors
- Checks: 267 Python and 102 frontend tests, Ruff, mypy, tsc, eslint and prettier passed
- The user noticed that `docs/engineering-impact.md`, asked for in the requirements, was never
  created. Added it from saved results and fresh counts, with draft resume bullets
- Measured Python test coverage for the first time: 89%, lines and branches together. The
  weakest parts are the evaluation commands (39% and 48%) and local model loading
- The user asked whether the resume numbers were accurate. Two were not good enough: the search
  scores came from 11 labels, and one bullet joined a Phase 6 score to the Phase 8 workflow.
  Measured every search method again with 137 labels and corrected both

### LangChain assistant, 2026-12-22

- The user asked for LangChain before Phase 10. Used it for something new, an assistant that chooses
  among the MCP tools, and left search and the workflow as they are
- `langchain-mcp-adapters` 0.3.2 does not support MCP 2, so wrote a small bridge
- Wrote and committed 24 questions with expected tools, then ran them once: right tools for 22, right
  decision for 24, $0.79. The prompt was not changed afterwards
- An automated security review found three real mistakes: a broken-off reply counted as free, the dose
  filter depended on the tool Claude chose, and a "needs a person" result did not stop the run. Fixed
- The API stopped working while the package was being added, because it reloaded before the
  installation finished. Restarted it
- Checked in Chrome at 1440 and 390 px with a real question and an emergency: no sideways scroll and no
  console errors. The first version had white source numbers on a white page; fixed
- Checks: 281 Python and 109 frontend tests, Ruff, mypy, tsc, eslint, prettier and the build passed

### Screens brought up to date, 2026-12-22

- The user asked for this, does not want accounts, and does not want the history. Removed `/history`
  and its code ([decision 17](decisions/0017-no-accounts-and-no-question-history.md))
- The evaluation page still showed searches with 11 labels. It now shows the run with 137 labels and
  the assistant run. Its text said people had marked the correct sections; Claude did, so corrected it
- The script that prepares that page would have failed on the assistant results. Fixed
- The landing page shows a real assistant run, label comparison and version changes
- Small screens have a menu with every main page. Before, only two were in the top bar
- Checked the production build in Chrome at 1440, 820 and 390 px: no sideways scroll or console errors
- Checks: 100 frontend tests, tsc, eslint, prettier and the build passed. Python code did not change

### Redis cache, 2026-12-22

- Measured the API with 1, 5 and 20 simulated people first. Only search was slow, so only search is cached
- Repeated questions: P95 with 20 people went from 1,958 to 114 ms. New questions did not get faster
- Stopped Redis while the API ran: searches took 0.15 to 0.18 seconds and none failed
- One new test had a race, and two tests expected the old `/ready` answer. One of those was still wrong in
  the commit that added the cache, and is fixed in the one after the documentation
- Checks: 291 Python and 101 frontend tests, Ruff, mypy, tsc, eslint and the build passed

### Faster new searches and API copies, 2026-12-22

- The reranker reads 8 instead of 20 passages for a named medication. The first version did that for every
  search. The full evaluation showed fewer correct sections without a named medication, so it was limited
- Tried one, two and three copies of the API. They are not faster on one laptop, but one can crash without
  failed searches. Three problems were found and fixed on the way ([results](benchmark-results.md))
- `benchmark_api.py` could repeat "new" questions between runs. Numbers now start from the time in
  milliseconds
- The user moved AWS ahead of Kafka, because many jobs ask for it
- Checks: 292 Python tests, Ruff and mypy passed

### Public version and limits for visitors, 2026-12-22

- Two container images and a setup for one server. On the laptop it ran 36 seconds after starting from
  nothing, with a copy of the database, and used about 1.9 GB of memory
- Tested as a visitor: 5 of 7 answers and 14 of 40 searches at once passed, the others got status 429.
  A made-up address did not avoid the limit, and the emergency check still worked
- Searched the logs of every service for words from the questions: none found
- PyTorch for Linux now comes without parts for graphics cards
- Written answers are off in the public version, because it has no Claude key
