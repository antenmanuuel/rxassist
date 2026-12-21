# 7. Combine two searches, then rerank

Date: 2026-12-21. Status: accepted, to be reviewed with the larger question set in Phase 13.

## Context

Searching by meaning was already strong but missed exact terms such as "salt substitutes".
Word search finds those and misses paraphrases. See the
[measurements](../benchmark-results.md).

## Decision

- Search by meaning in PostgreSQL and by words (BM25) in OpenSearch at the same time, 50
  sections each.
- Combine the lists with reciprocal rank fusion, which uses positions and not scores.
- Let a small cross-encoder, `cross-encoder/ms-marco-MiniLM-L6-v2`, order the best 20.
- If a question names a medication we hold, search only its labels. The page says so and
  offers to search all labels.
- OpenSearch returns only passage numbers. The text always comes from PostgreSQL, which
  also drops anything that is no longer current.
- If OpenSearch is down, search by meaning continues and the response says that it is
  incomplete.
- `rxassist-index` builds a complete new word index and then switches to it in one step.

## Consequences

- One search takes about 160 ms instead of 10 ms.
- The gain over meaning alone is modest. If the larger question set does not confirm it,
  the simpler search should win and OpenSearch can go.
- One more service to run, with about 1 GB of memory.
- The local OpenSearch has no password and accepts connections only from this computer. A
  deployment must turn its security on.
- The filter knows only stored names. "Zoloft" and misspelled names search all labels.
- The filter hides other labels that mention the medication, such as an antibiotic label
  that warns about warfarin. "Search all labels" shows them.

## Alternatives

- **Meaning only:** simplest and fastest, and it finds a correct section equally often. It
  orders results slightly worse and misses some exact terms.
- **Fusion without reranking:** fast, but worse than meaning only in our tests.
- **A larger reranker:** no clear gain for about five times the work.
- **Adding the scores together:** BM25 and cosine scores have different scales, so this
  needs weights that we have too few questions to choose.
