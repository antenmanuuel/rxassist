# 6. Measure two simple searches before building a better one

Date: 2026-12-21. Status: accepted.

## Context

Phase 5 adds OpenSearch, rank fusion and reranking. Without a baseline nobody could tell
whether they help. Answers must also point to an exact place in an exact label version.

## Decision

- Build word search and search by meaning in PostgreSQL, and measure both untuned.
- Split each section at line breaks into passages of up to 256 tokens. Split a line by
  sentence, then by word, only if it is too long alone. Passages do not overlap.
- Store the start and end of each passage in its section text.
- Add the medication name and the headings to a passage before indexing it. "Take it on
  an empty stomach" does not say what "it" is.
- Use the `BAAI/bge-small-en-v1.5` model, fixed to one revision, on our own computer.
- Compare a question with every passage. Do not add an approximate vector index.
- Return one result per section, and only from current label versions.
- Record the model and passage size with every passage. `rxassist-index` rebuilds only
  what does not match the settings.
- Keep questions out of addresses. The API takes them by POST, and the web page puts them
  after the "#", which browsers do not send to a server.

## Consequences

- Every result can be traced to its exact words, and passages can be rebuilt at any time.
- No questions leave the computer and embedding costs nothing.
- The API needs PyTorch, which is large and takes a few seconds to load.
- Checking every passage gets slower as the collection grows. Measure again before
  adding an index.
- `ts_rank` in PostgreSQL does not consider how rare a word is, so this is not BM25.
- Changing the model to one with another vector size needs a migration.
- Search always returns the closest passages, even if none answers the question. The page
  says so. Deciding when not to answer comes with Phases 6 and 8.

## Alternatives

- **Start with OpenSearch:** better word ranking, but another service before we know
  that we need it.
- **A paid embedding service:** possibly better quality, but it costs money and receives
  every question.
- **An HNSW index:** faster on large collections, but it can miss results. One question
  takes about 10 ms without it.
- **Whole sections:** simpler, but the longest has over 17,000 characters and the model
  reads at most 512 tokens.
