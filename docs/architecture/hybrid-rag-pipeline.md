# Hybrid retrieval pipeline

Status on 2026-12-21: implemented.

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
    rerank -->|best 8, only when asked| claude[Claude: decision, statements, quotes]
    claude --> check[Find every quote and number in its passage]
    check -->|only what passed| answer([Written answer with citations])
```

| Step | Code | Why it is there |
|---|---|---|
| Names | `match_medications` in `retrieval/search.py` | Keeps other medications out of the results |
| Meaning | `_by_meaning` in `retrieval/search.py` | Finds paraphrases |
| Words | `retrieval/word_index.py` | Finds exact terms |
| Fusion | `fuse` in `retrieval/search.py` | Makes one list from two different scales |
| Reading | `_read` in `retrieval/search.py` | PostgreSQL decides what is current |
| Reranking | `retrieval/reranking.py` | Reads the question and passage together |
| Writing | `generation/claude.py` | Plain words, within a spending limit |
| Checking | `check` in `generation/answers.py` | Removes statements with invented quotes |

The reasons are in [decision 7](../decisions/0007-rerank-combined-results.md) and
[decision 8](../decisions/0008-check-every-quote-in-code.md), and the measurements in [benchmark results](../benchmark-results.md).
