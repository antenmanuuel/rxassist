# Hybrid retrieval pipeline

Status on 2026-12-21: everything up to the returned passages is implemented. Writing an
answer (dashed) is planned for Phase 6.

```mermaid
flowchart TD
    question([Question]) --> names[Find medication names]
    names -->|only their labels| meaning[Meaning: pgvector, best 50 sections]
    names -->|only their labels| words[Words: OpenSearch BM25, best 50 sections]
    meaning --> fusion[Reciprocal rank fusion]
    words --> fusion
    words -. OpenSearch down: skipped and reported .-> fusion
    fusion -->|best 20| read[Read text and versions from PostgreSQL]
    read --> rerank[Cross-encoder reranking]
    rerank -->|best 5| passages([Passages with label, version and position])
    passages --> answer[Written answer with checked citations]

    classDef planned stroke-dasharray: 5 5
    class answer planned
```

| Step | Code | Why it is there |
|---|---|---|
| Names | `match_medications` in `retrieval/search.py` | Keeps other medications out of the results |
| Meaning | `_by_meaning` in `retrieval/search.py` | Finds paraphrases |
| Words | `retrieval/word_index.py` | Finds exact terms |
| Fusion | `fuse` in `retrieval/search.py` | Makes one list from two different scales |
| Reading | `_read` in `retrieval/search.py` | PostgreSQL decides what is current |
| Reranking | `retrieval/reranking.py` | Reads the question and passage together |

The reasons are in [decision 7](../decisions/0007-rerank-combined-results.md) and the
measurements in [benchmark results](../benchmark-results.md).
