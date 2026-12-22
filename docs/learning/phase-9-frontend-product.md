# Phase 9: the frontend product

## In one paragraph

The parts of RxAssist existed, but a reader could not do much with them side by side. Phase 9
added the missing screens: compare two labels, see what changed between versions, find words in a
label, filter medications, keep a private history, see how well the search and answers did, and
run the MCP tools without an assistant. None of these screens needs a paid Claude call.

## Words to know

- **Server component:** React code that runs on the server and sends finished HTML. It is the
  default in Next.js. Most pages here are server components.
- **Client component:** code that also runs in the browser, marked `"use client"`. Needed for
  typing, clicking and browser storage.
- **Suspense:** shows a placeholder for a slow part of a page while the rest appears.
- **`localStorage`:** a small store in one browser. The server never sees it.
- **Longest common subsequence (LCS):** the longest list of words that two texts share in the
  same order. Everything else was added or removed. This is how a diff works.
- **Facet:** a filter with counts, such as "store brand (30)".
- **Proxy route:** a small address on our own website that passes a request to the API, so the
  browser never talks to the API itself.

## What was built

| Screen | Main files in `frontend/src` | Idea |
|---|---|---|
| `/compare` | `components/label-comparison.tsx`, `lib/topics.ts` | Same topic from two labels, side by side |
| `/history` | `lib/history.ts`, `components/history-list.tsx` | Kept in the browser only, off by default |
| `/evaluation` | `lib/evaluation.ts`, `scripts/summarize-evaluation.mjs` | Numbers copied from saved results, with every failure |
| `/labels/<id>/changes` | `lib/diff.ts`, `components/label-changes.tsx` | Word-by-word changes between versions |
| "Find in this label" | `lib/find.ts`, `components/label-finder.tsx` | Highlights without changing the page |
| `/medications` filters | `lib/medication-filters.ts`; `facets.py` in `packages/core` | Brand, form and company |
| `/connect` forms | `components/tool-trial.tsx`; `tools.py` in `services/api` | Real MCP calls |

## How a tool runs from the page

```
form ──► /api/tools (Next.js) ──► /api/v1/tools/call (FastAPI)
                                       │ MCP connection in memory
                                       ▼
                         MCP server: checks input, limits calls
                                       │ read-only connection
                                       ▼
                                  PostgreSQL
```

The browser holds no token. The form fields come from the schema that the server gives to
assistants, so there is one description of each input and not two.

## Why each choice

- **History in the browser.** Questions can be about someone's health. Not storing them on the
  server is safer than protecting them there.
- **Our own diff.** We needed words, not lines, and to pair label sections first. The method
  is short enough to explain. Very large rewrites show both texts instead of freezing the page.
- **Showing failures.** The evaluation page lists every failed question. A score without its
  failures says little.
- **A rule for "store brand".** RxNorm's brand names missed Excedrin and Pepto Bismol, so the
  rule uses the company and the product name. It was read against every stored product.
- **The real MCP server for the forms.** Calling the Python functions directly would skip the
  server's own checks and limits.

## What can go wrong

| Failure | What happens |
|---|---|
| The API is down | The form says so and keeps what was typed |
| A wrong input | The browser stops most of them; the server explains the rest |
| Too many calls | "Too many calls. Wait a minute", shared by all visitors |
| Browser storage is cleared | The history is gone, and there is no copy |
| The page and the server disagree on inputs | A test fails |

## Interview questions

1. Why not call the MCP server from the browser? *It would need its token in the page, where
   anyone can read it, or a server that accepts any website. The API makes the call instead,
   on read-only connections.*
2. How do you know that a tool cannot change data? *No tool writes. If one did by mistake,
   PostgreSQL would refuse, because the connection is read-only.*
3. How does the diff work? *Pair the sections, set aside the shared start and end, find the
   longest common list of words in the rest, and mark everything else as added or removed.*
4. What does it cost? *Memory and time grow with the product of the two lengths, so there is a
   limit, and past it both texts are shown.*
5. Why is the history not on the server? *It is about health, there is no sign-in yet, and the
   safest data is data we never receive.*
6. What is missing? *Browser tests that run by themselves; pages were checked with scripts and by
   eye. They fit in Phase 15.*
