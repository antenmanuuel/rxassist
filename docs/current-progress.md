# Current progress

Updated: 2026-12-22, midday

**Phases 1 to 9** are built and tested; the review with the user is still open. All work
happens on `main`.

## Working

- 137 real labels for 88 active ingredients, loaded from DailyMed with a command that is safe to
  repeat: 94 over-the-counter products (name brands, CVS, Walgreens and Walmart) and 43
  prescription labels. The first 11 also have their previous version
- Every page and result says whether a product needs a prescription
- Questions about a symptom, such as "I have a headache", list over-the-counter products whose
  label names it, with warnings and links to stores
  ([decision 11](decisions/0011-list-products-for-a-symptom.md)). Claude compares those labels on
  request, one short entry for each product. Signs to see a
  doctor first are copied from the labels and shown at the top
- The closest CVS, Walgreens and Walmart from the reader's current location, with directions, from
  our own list of 19,750 stores ([decision 12](decisions/0012-find-stores-in-our-own-copy.md))
- Medications matched through RxNorm; every stored product has its ingredient
- API for medications, labels, versions and sections
- Search with suggestions while typing, by ingredient or brand name
- Label pages with colored links from eight common questions to the matching section
- Landing page with common symptoms, two examples from real labels, and a live system status page
- `rxassist-index` prepares labels for search; `rxassist-evaluate` measures the search
- Search page for questions, with links to the exact section. It combines BM25 and meaning,
  reranks the results, and limits them to medications named in the question
- Search by meaning continues when OpenSearch is down, and the page says so
- Two question sets, 53 answerable questions in total. The first five results hold a
  correct section for 50 of them ([results and limits](benchmark-results.md))
- Written answers on request, with progress, sources behind every sentence, and a button to
  copy. Statements whose quote or numbers are not in the label are removed
- Three Claude models compared on 70 questions ([results](benchmark-results.md))
- Every Claude call is recorded with its cost and stops at a monthly limit
- Answers through a LangGraph workflow (Phase 8) that searches each medication separately
- MCP server with eleven read-only tools that return readable text and structured data, five resources and six prompts, over STDIO or HTTP with
  a token ([setup](mcp-setup.md)). The web app explains how to connect at `/connect`, with
  real calls for three requests, every tool with an example, the prompts, resources and commands
- Phase 9: `/compare` shows the same topic from two labels side by side, and `/evaluation`
  shows the saved search and answer measurements and every failed question. Label pages
  have "Find in this label", and `/labels/<set id>/changes` compares two stored versions. The medications page
  can be narrowed by brand, generic or store brand, by form and by manufacturer. Ten of the eleven MCP tools can be run on `/connect`
  ([decision 15](decisions/0015-try-tools-through-the-api.md))
- `/assistant`: a LangChain agent that chooses among eight MCP tools for questions with several parts
  ([decision 16](decisions/0016-let-claude-choose-tools-with-langchain.md)). Right tools for 22 of 24
  questions
- Redis keeps the results of slow searches for an hour, shared by every copy of the API
  ([decision 18](decisions/0018-cache-slow-searches-in-redis.md))
- The whole system runs on one server from two container images, with nginx in front and a limit for each
  visitor ([decision 21](decisions/0021-limit-visitors-at-the-edge.md)). Tried on the laptop, not on AWS
- GitHub Actions runs every check after each push
- 292 Python tests and 103 frontend tests

## Next

1. Review Phases 1 to 9 with the user, including the 70 questions and a sample of answers
2. Connect Claude Code and try the questions on `/connect`. No assistant conversation was tested
3. AWS with CDK and deployment from GitHub Actions, then Kafka
4. Then Phase 10: load labels and store lists through Kafka, compared with loading them directly

## Open issues

- FDA safety communications are not stored, so assistants cannot search them
- Gas-X is listed as dimethicone, not simethicone, because its label codes the ingredient
  as "DIMETHICONE, UNSPECIFIED" (UNII 92RU3N3Y1O). We keep the label's code as it is
- The store links for CVS and Walmart were not checked by hand
- The emergency and symptom rules have not been reviewed by a clinician
- Setup for Claude Desktop follows the official guide but was not tried
- The API key was pasted into a chat on 2026-12-21. Replace it in the Claude Console
- Two answers of the assistant in the browser used about $0.07; nobody judged its statements yet
- Limits for each visitor exist only behind the public edge, not in the development setup
- Stopping an answer keeps its highest possible cost, about $0.10 with Sonnet
- Support for statements was judged by Claude, not by a person
- Claude wrote the 60 questions and their expected sections; the user has not reviewed
  them. The sets are small, so small differences between methods mean little
- DailyMed's rate limit is undocumented as far as we found; we send at most 2 requests
  per second
- Tables are stored as plain rows, so merged cells lose their alignment. The label page
  tells readers to use the original
- The gain from reranking is modest. Review decision 7 with the larger set in Phase 13
- Misspelled names do not limit the search
- Emergency signs and symptom rules were written by Claude and need a clinician's review
- The CVS and Walmart links were not checked by hand; both sites block automated browsers
- A question about a medicine and a symptom together, such as "I take warfarin and have a
  headache", gets the usual search and no list
- The store list is a copy. Run `rxassist-stores` to refresh it; the CVS part was collected on
  2026-09-06
- Symptom answers from Claude were read only for headache, heartburn and allergies. They take 18 to
  30 seconds
- DailyMed has no prices, and no store shares its stock with everyone
- Drugstore questions are not in the measured question sets yet (Phase 13)
- Stored versions cannot be parsed again by a command yet
- Search always returns its closest passages, even when no label answers the question.
  Written answers do say so
- The filter on the medications page puts its text in the web address. Questions and
  suggestions do not. Review this before any deployment (Phase 12)
- A page for a missing label shows "Page not found" but returns status 200, because
  streaming has already started
- Generated API types can go stale until CI checks them (Phase 15)
- No browser end-to-end tests yet; pages were checked by hand with Playwright
