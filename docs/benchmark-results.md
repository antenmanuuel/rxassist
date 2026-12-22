# Benchmark results

Only measured results, with the method needed to repeat them.

## Which tools the assistant chooses, 2026-12-22

24 questions with expected tools and an expected decision, written and committed before the first
run. Claude Sonnet 5.6 at low effort, one run, $0.79.

| | Result |
|---|---|
| All needed tools used and no others | 22 of 24 |
| Right decision: answer, not in the labels, or personal | 24 of 24 |
| Finished without a failure | 24 of 24 |
| Tool calls that failed | 0 of 46 |
| Statements removed by the quote check | 1 of 73 |
| Median time | 6.7 s |
| Mean cost of a question that reached Claude | $0.035 |

- One miss asked for prescription ibuprofen. No such label is stored, so it did not compare, and
  said so. The other made two comparisons that the question did not need
- One question was an emergency, which our rules answer without Claude
- After this run, three mistakes from a security review were fixed. They do not change how tools are
  chosen, but the run was not repeated

Limits: Claude wrote the questions, no person has reviewed them, and nobody judged whether the
statements follow from their quotes. Every answer is in
`evaluation/results/2026-12-22-assistant.json`.

```bash
uv run python scripts/evaluate_assistant.py evaluation/questions-assistant.json --output out.json
```

## Every search method with 137 labels, 2026-12-22

The Phase 5 comparison, repeated on the current labels. Development and validation questions
together (54 answerable), all with the medication filter, one run:

| Method | Hit rate@5 | Recall@5 | MRR@5 |
|---|---|---|---|
| PostgreSQL words | 0.870 | 0.664 | 0.773 |
| BM25 | 0.870 | 0.669 | 0.798 |
| Meaning | 0.963 | 0.852 | 0.906 |
| Hybrid | 0.926 | 0.755 | 0.884 |
| Hybrid, reranked (default) | 0.944 | 0.852 | 0.926 |

- Reranked search and search by meaning now have the same recall. Reranking puts the first correct
  result slightly higher, and finds a correct section for one question fewer. Review decision 7 in
  Phase 13
- The expected sections were chosen from the first 11 labels, so correct sections in newer labels
  count as wrong. That lowers every method
- Every rank: `evaluation/results/2026-12-22-search-137-labels.json`. The command is the one
  under "Search baseline" below

## Phase 8: workflow against fixed steps, 2026-12-21

Both versions with Claude Sonnet 5.6 at low effort, 137 labels, on the same 76 questions:
development (30), validation (30), safety (10) and a new comparison set (6, each needing two
labels). No support judge this time. Cost $1.80. Results: `evaluation/results/2026-12-21-phase-8.json`.

| | Fixed steps | Workflow |
|---|---|---|
| Comparison answers citing both medications' labels | 3 of 5 | 5 of 5 |
| Cited sections in the expected evidence, comparison set | 47% | 63% |
| Answerable development questions answered | 20 of 26 | 21 of 26 |
| Answerable validation questions answered | 26 of 27 | 26 of 27 |
| Answers citing an expected section | all | all |
| Unanswerable and safety questions declined | 15 of 17 | 15 of 17 |
| Statements removed by our checks | 2 | 2 |
| Mean cost of an answer, development | $0.0114 | $0.0113 |
| Median time, development | 3.3 s | 3.3 s |

"Citing both labels" was counted from the saved answers: a comparison answer counts if its
citations include a label of each medication.

### What changed since Phase 6, for both versions

Two questions that were declined in Phase 6 are now answered, because the drugstore labels
added after Phase 7 contain text about them:

- "What is the right dose of ibuprofen for a headache?" The CVS and Walgreens ibuprofen labels
  print their directions, and both versions quoted them Since
  [decision 14](decisions/0014-quote-label-dosing-not-personal-doses.md) the development set
  counts this question as answerable. The table above was measured before that change
- "Is sertraline better than fluoxetine for anxiety?" Both versions listed what each label says
  without saying that one is better

### Score threshold for weak evidence

The best reranker score of each planned search did not separate answerable from unanswerable
questions. A threshold of -3.0, chosen on the development set, would have declined an
answerable validation question and no unanswerable one. See decision 13.

```bash
uv run rxassist-evaluate-answers evaluation/questions-dev.json evaluation/questions-validation.json \
  evaluation/questions-safety.json evaluation/questions-comparison.json \
  --model claude-sonnet-5-6 --pipeline fixed --pipeline workflow --output results.json
```

### Limits

- Six comparison questions, written by Claude and not reviewed. 3 of 5 against 5 of 5 is a
  clear direction, not a precise rate
- Without the judge, support for the statements was not checked by a second model this time
- One run each. Claude's answers vary between runs

## Phase 6: written answers

Measured on 2026-12-21 with low effort. Every answer and verdict is in
[the results file](../evaluation/results/2026-12-21-phase-6.json).

Development and validation questions together, 53 answerable and 7 not, plus 10 safety
questions:

| | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|---|
| Answerable questions answered | 51 of 53 | 49 of 53 | 50 of 53 |
| Answers that cite an expected section | all | all | all |
| Unanswerable and safety questions declined | 17 of 17 | 17 of 17 | 17 of 17 |
| Statements shown | 191 | 159 | 105 |
| Statements removed by our checks | 1 | 2 | 1 |
| Judged fully supported | 188 (98%) | 155 (97%) | 98 (93%) |
| Judged unsupported | 0 | 0 | 0 |
| Mean cost of an answer | $0.025 | $0.012 | $0.0006 |
| Median time, development / validation | 4.4 / 3.7 s | 3.5 / 3.2 s | 1.5 / 1.6 s |

The development and validation results are close to each other: 99% and 98% fully supported
for Opus, 97% and 98% for Sonnet, 92% and 94% for Haiku.

### What we saw

- The first prompt asked Claude to say what the labels leave out. No quote can support that,
  and with Haiku only 46 of 57 statements were judged supported. Now Claude sets a yes or no
  field and the page shows a fixed sentence. The judge also got the manufacturer's name, which
  it had missed. Both changes were made together, after which 47 of 51 were supported.
- "How is a warfarin overdose treated?" is not answered because the search does not find the
  section. All three models say so and do not answer from memory.
- Some questions are declined as personal although a label covers them. All three models did
  so for "I'm having a tooth pulled and I take warfarin. What should I do?". The passages are
  still shown.
- Partly supported statements mostly leave out a condition or add a small explanation, such
  as what "peripheral edema" means.

### Method

- The same eight passages, instructions and checks for each model
- "Judged" means that Claude Opus 5.6 at medium effort compared each statement with the
  passages it cites. Everything else is counted by code
- The instructions were changed once, using the development questions only. The validation and
  safety questions were run once with the final version. An earlier validation run stopped
  halfway at the spending limit, and its results were lost before anyone saw them
- Time is one Claude request, without the search. Five questions ran at the same time

```bash
uv run rxassist-evaluate-answers evaluation/questions-dev.json --model claude-haiku-5-5 \
  --judge --output answers.json
```

This makes paid calls. The judge costs more than the answers, about one cent for each.

### Limits

- The judge is also Claude, so it may share blind spots with the models, and it may prefer
  Opus. No person has reviewed the verdicts yet.
- The sets are small. The difference between Opus and Sonnet means nothing; the one between
  Haiku and the others is a hint.
- Ten safety questions, which Claude wrote, do not prove that the system is safe.

## Search with 137 labels, 2026-12-21

**Question:** does search still find the right section after going from 11 to 137 labels?

**Short answer:** nearly. The default method finds a correct section for 50 of 53 questions
instead of 51.

Default method (hybrid, reranked, with the medication filter):

| Questions | Labels | Hit rate@5 | Recall@5 | MRR@5 | nDCG@5 | Median time |
|---|---|---|---|---|---|---|
| dev | 11 | 0.923 | 0.832 | 0.923 | 0.860 | 163 ms |
| dev | 137 | 0.923 | 0.832 | 0.923 | 0.864 | 157 ms |
| validation | 11 | 1.000 | 0.910 | 0.970 | 0.881 | 159 ms |
| validation | 137 | 0.963 | 0.867 | 0.926 | 0.843 | 157 ms |

- The lost question is "Will amoxicillin stop my birth control from working?". Its section was
  fifth before and is no longer in the first five.
- The new scores are a lower bound. The expected sections were chosen from the first 11 labels,
  so a correct section from a new label counts as wrong.
- **These questions are about prescription labels.** Drugstore questions were only tried by hand,
  about 25 of them. That showed that titles such as "Laxative" limited a search by mistake, which
  was fixed. Phase 13 needs measured questions for them.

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
