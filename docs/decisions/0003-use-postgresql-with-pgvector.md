# 3. Use PostgreSQL with pgvector as the source of truth

Date: 2026-12-21. Status: accepted. The extension is installed; no embeddings yet.

## Context

We need relational data with strict versioning (labels, versions, sections) and
vector similarity search over passages from those same records.

## Decision

Keep both in PostgreSQL, using the pgvector extension for embeddings. OpenSearch
arrives in Phase 5 for BM25 and holds only data that can be rebuilt.

## Consequences

- A passage and its embedding can be written in one transaction, so they cannot
  disagree about the label version.
- Vector search can filter by medication or section with ordinary SQL.
- One database to run and back up.
- Vector search shares resources with everything else. That is fine at about 1,000
  documents and should be measured again if the corpus grows a lot.

## Alternatives

- **A dedicated vector database:** built for large scale, but adds a second store
  to keep consistent.
- **OpenSearch for both keyword and vector search:** possible, but it should not be
  the source of truth for versioned records.
