# 18. Cache slow searches in Redis

Date: 2026-12-22. Status: accepted.

## Context

Under load only search was slow: P95 went from 188 ms for one person to 1,958 ms for 20
([baseline](../benchmark-results.md)). The reranking model scores one search at a time.

## Decision

Keep the results of reranked searches in Redis for one hour, shared by every copy of the API and the
MCP server.

- **Key:** a hash of the question, the filters, both model versions, and the newest label version and
  passage in PostgreSQL. New labels change the key, so old results are never found again
- **Clearing:** `rxassist-index` also raises a generation number in Redis, because results found
  while OpenSearch is being rebuilt can be out of date with the same rows in PostgreSQL
- **Stampedes:** the first caller takes a lock with a time limit. The others wait for its result
- **Failure:** a call to Redis may take 0.25 seconds. After an error the app works without Redis for 5
  seconds, then tries again
- **Not stored:** results found without OpenSearch, because they are incomplete
- **Privacy:** Redis gets a hash instead of the question, and writes nothing to disk. Someone with
  access to Redis could still test a guessed question. That is why entries expire
  ([decision 17](0017-no-accounts-and-no-question-history.md))

## Consequences

- Repeated questions are about 17 times faster at P95 with 20 people. New questions are not faster
- One more service to run. It is optional
- Every search still asks PostgreSQL one small question, to build the key

## Alternatives

- **A cache in each process:** no extra service, but copies of the API would not share it, and could
  not be cleared together.
- **Caching the other requests:** they already answer in under 80 ms with 20 people, except symptom
  products (409 ms). Look at those next.
- **Only an expiry time:** a changed label could show old text for an hour.
- **Caching written answers:** saves money too, but keeps text about a person's question. Decide with
  the user.
