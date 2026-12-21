# Benchmark results

Only measured results, with the method needed to repeat them.

## Combined and reranked search, 2026-12-21

**Question:** do BM25, rank fusion, reranking and a medication filter improve on the
baseline below?

**Short answer:** reranking helps modestly. BM25 and fusion alone do not. No method is best
on every measure, and the question sets are too small to call a clear winner.

All rows use the medication filter.

| Method | Questions | Hit rate@5 | Recall@5 | MRR@5 | nDCG@5 | Median time |
|---|---|---|---|---|---|---|
| PostgreSQL words | dev | 0.885 | 0.740 | 0.782 | 0.716 | 3 ms |
| BM25 | dev | 0.885 | 0.662 | 0.856 | 0.684 | 4 ms |
| Meaning | dev | **1.000** | **0.893** | 0.912 | 0.857 | 8 ms |
| Hybrid | dev | 0.923 | 0.784 | **0.923** | 0.820 | 10 ms |
| Hybrid, reranked | dev | 0.923 | 0.832 | **0.923** | **0.860** | 163 ms |
| PostgreSQL words | validation | 0.889 | 0.682 | 0.824 | 0.686 | 4 ms |
| BM25 | validation | 0.852 | 0.707 | 0.796 | 0.692 | 4 ms |
| Meaning | validation | 0.926 | 0.824 | 0.926 | 0.823 | 10 ms |
| Hybrid | validation | 0.926 | 0.762 | 0.861 | 0.745 | 9 ms |
| Hybrid, reranked | validation | **1.000** | **0.910** | **0.970** | **0.881** | 159 ms |

Every rank, with and without the filter, is in
[`evaluation/results/2026-12-21-phase-5.json`](../evaluation/results/2026-12-21-phase-5.json).
Two runs gave the same quality scores.

### What we saw

- **Fusion made results worse than meaning alone.** Rank fusion trusts both lists equally,
  but BM25 is the weaker one here. It pushed correct sections out of the first five.
- **Reranking repaired that.** Compared with meaning alone it ordered 18 of 53 questions
  better, 12 worse and 23 the same, by nDCG@5. Both found a correct section for 51 of 53.
- **They fail on different questions.** Meaning alone misses salt substitutes with
  lisinopril and "Which thyroid medicine must be taken on an empty stomach?". Reranking
  misses the treatment of a warfarin overdose and ibuprofen with lisinopril.
- **The medication filter** left most scores the same or slightly better. Hybrid search on
  the validation questions got slightly worse.
- **Reranking takes about 150 ms more**, nearly all of the search time.

### Also tried

Measured once each and not adopted:

- **`BAAI/bge-reranker-base`**, 12 times as many parameters: no clear gain (nDCG@5 0.855
  dev, 0.896 validation) and about five times as slow in the same test.
- **10 or 50 candidates** instead of 20, candidates from meaning only, and counting meaning
  twice in the fusion: some better, some worse, always by one or two questions.
- **Passages of 128 or 384 tokens** instead of 256: reranked nDCG@5 was 0.863 and 0.857 on
  dev, 0.875 and 0.885 on validation.

These settings were chosen before measuring and kept: 256 tokens, 50 candidates from each
search, 20 for the reranker, and a fusion constant of 60. Picking the highest number from
this many small tests would mostly pick luck.

### Method and limits

- The method of the baseline below, plus 30 validation questions (27 answerable). They were
  written and committed before any Phase 5 code, and are harder on purpose: a brand name
  that is not stored, a spelling mistake, and questions that name no medication.
- The choice of the default method used both sets. Neither can now show how good the final
  search is on new questions. Phase 13 adds a held-out set for that.
- Claude wrote both sets. A person has not reviewed them.

## Search baseline, 2026-12-21

**Question:** without any tuning, how well does each simple search find the right section?

| Method | Recall@5 | Precision@5 | Hit rate@5 | MRR@5 | nDCG@5 | Median time |
|---|---|---|---|---|---|---|
| Words (PostgreSQL full-text) | 0.721 | 0.392 | 0.885 (23 of 26) | 0.777 | 0.695 | 3 to 4 ms |
| Meaning (BGE embeddings) | 0.893 | 0.500 | 1.000 (26 of 26) | 0.912 | 0.857 | 10 to 11 ms |

Two runs gave the same quality scores. The time ranges cover both runs.

### What the numbers mean

- **Hit rate:** how often at least one correct section is in the first five results.
- **Recall:** the share of all correct sections that is in the first five.
- **Precision:** the share of the five results that is correct. Many questions have fewer
  than five correct sections, so 1.0 is out of reach.
- **MRR:** 1 if the first correct result is on top, 1/2 if it is second, and so on.
- **nDCG:** like recall, but correct results near the top count more.

### What we saw

- Word search missed three questions entirely: how a warfarin overdose is treated,
  ibuprofen with lisinopril, and quitting sertraline "cold turkey". For the last two the
  label uses other words, "NSAIDs" and "abrupt discontinuation".
- Word search put the right section first for "How many times a day is albuterol
  inhalation solution used?", where search by meaning put it second.
- Each method wins on some questions. That is the reason to try combining them in Phase 5.

### Method

- Data: the current versions of 11 labels, split into 1,018 passages from 558 sections
- Questions: `evaluation/questions-dev.json`, 30 in total. The 26 that the labels can
  answer are scored. The other 4 are kept for testing when the system should say it does
  not know
- A result is correct if its section is on the question's list. The lists were written
  before any search result was seen, and each quotes a passage that the command checks
  against the database. One wrong entry was found that way and removed before scoring
- Every search covers all labels and returns at most one result per section
- Index: `BAAI/bge-small-en-v1.5@5c38ec7c/lines-256`
- Times: one question after another on an Apple silicon laptop, with the model already
  loaded on the CPU. They include the database query and exclude HTTP

Repeat it after loading and indexing the labels:

```bash
uv run rxassist-evaluate evaluation/questions-dev.json evaluation/questions-validation.json
```

### Limits

- The table shows Phase 4 as it was measured. The command now measures every method.
- The set is small. One question changes the hit rate by almost 4 points, so small
  differences mean nothing.
- Claude wrote the questions and the expected sections. A person has not reviewed them.
- This is a development set. It will be used to choose settings, so later results on it
  will look better than on new questions. Phase 13 adds a held-out set.
- The times say nothing about many users at once or a larger collection.
