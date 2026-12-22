# 19. Rerank fewer passages for a named medication

Date: 2026-12-22. Status: accepted.

## Context

The reranking model takes most of a search, and its time grows with the passages it reads. New questions
still wait for it, because the cache only helps repeated ones.

## Decision

Read 8 passages instead of 20 when the search is limited to chosen labels and returns at most five
results. Otherwise read 20, as before.

The rule was set before measuring: the smallest number that does not lower Recall@5 on the development
questions and lowers nDCG@5 by at most 0.01. That was 8.

## Consequences

- Twice as many new searches per second, and P95 with 20 people falls from 1,880 to 857 ms
- Recall@5 over both question sets goes from 0.852 to 0.847, and MRR@5 from 0.926 to 0.932
- Written answers use eight sources and still read 20 passages. That was not measured with fewer

## Alternatives

- **8 passages everywhere:** Recall@5 without a named medication fell from 0.868 to 0.780.
- **No reranking:** embeddings alone find as many sections and are faster, but put the best one first
  less often. Worth checking again in Phase 13.
- **A graphics processor:** faster, but not on the small servers we can afford.
