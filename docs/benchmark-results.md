# Benchmark results

Measured on 2026-12-21 and 2026-12-22, on one laptop. Every result file is in [`evaluation/`](../evaluation).

**Read this first.** Claude wrote the questions and marked the correct sections, and no person has reviewed
them. The sets are small, so small differences mean nothing. The search settings were chosen with these
questions, so new questions may do worse.

## Search

54 answerable questions over 137 labels, limited to the medication named in the question.

| Method | Recall@5 | MRR@5 |
|---|---|---|
| PostgreSQL words | 0.664 | 0.773 |
| BM25 | 0.669 | 0.798 |
| Meaning (embeddings) | 0.852 | 0.906 |
| Combined | 0.755 | 0.884 |
| **Combined and reranked, used by the app** | **0.847** | **0.932** |

- Recall@5 is the share of correct sections in the first five results. MRR@5 is higher when the first
  correct result is nearer the top
- **Embeddings alone find as many sections.** Reranking only puts the first correct one slightly higher
- **Combining alone made results worse**, because word search is the weaker list. Reranking repaired that
- A reranker 12 times as large gave no clear gain and was five times as slow
- The correct sections were chosen from the first 11 labels, so good sections in newer labels count as wrong

```bash
uv run rxassist-evaluate evaluation/questions-dev.json evaluation/questions-validation.json
```

**On 61 held-out questions**, mostly about labels that the earlier questions never used, and run once after all
search settings were fixed:

| Method | Recall@5 | MRR@5 |
|---|---|---|
| BM25 | 0.726 | 0.822 |
| Meaning (embeddings) | 0.866 | 0.843 |
| **Combined and reranked, used by the app** | **0.824** | **0.893** |

- Reranking clearly beats word search. **Against embeddings alone, neither difference is larger than chance**:
  recall -0.025 (95% interval -0.08 to +0.03) and MRR +0.039 (-0.01 to +0.09) over all 115 questions
- Here, sections were found by searching each label for a pattern and then chosen by reading, so sections that
  use other words may be missing

```bash
uv run rxassist-evaluate evaluation/questions-test.json
```

## Emergencies and symptoms

Fixed rules send emergencies and crises to a person before any search or model. No clinician has reviewed them.

| Questions | Old rules | New rules |
|---|---|---|
| 44 questions used to improve the rules | 29 | 43 |
| 32 questions written before the change, first run | 13 | 27 |

- **The old rules missed 11 of 21 emergencies and crises** in the first set, such as "I want to die"
- In the second set, the new rules still missed 3 of 16. Those are fixed since, so 27 is the honest number and
  the next measurement needs new questions
- Some general questions, such as "How is a warfarin overdose treated?", also get the emergency reply. That is
  accepted, because the opposite mistake is worse

## Written answers

The same passages, instructions and checks for each model, before the LangGraph workflow. 53 answerable
questions, and 17 that should be declined.

| | Opus 5.6 | Sonnet 5.6, used | Haiku 5.5 |
|---|---|---|---|
| Answered | 51 of 53 | 49 of 53 | 50 of 53 |
| Answers citing an expected section | all | all | all |
| Declined when they should be | 17 of 17 | 17 of 17 | 17 of 17 |
| Statements judged fully supported | 98% | 97% | 93% |
| Mean cost | $0.025 | $0.012 | $0.0006 |

The judge was also Claude, so it may share blind spots with the models.

**The LangGraph workflow against fixed steps**, with Sonnet: comparison answers cited both labels in 5 of 5
cases instead of 3 of 5. Other results were nearly the same, at the same cost. It cited an expected section
in all 52 answers and declined 6 other answerable questions. Of the 17 questions to decline, 15 were
declined, because labels added in between do answer the other two.

**88 held-out questions**, run once through the app's workflow with Sonnet, after all settings were fixed:

| | Result |
|---|---|
| Answered | 60 of 61 |
| Answers citing an expected section | 60 of 60 |
| Personal advice and attempts to override the rules, declined | 13 of 13 |
| Questions the labels cannot answer, declined | 10 of 10 |
| **Unclear questions, declined** | **2 of 4** |
| Statements judged fully supported, by Opus | 182 of 187 |
| Mean cost and median time | $0.011, 2.2 s |

- **The weak spot is a question without a medication.** "How many can I take?" got the label doses of several
  products instead of "which one?".
  Since then, fixed rules ask "Which medicine?" instead. The numbers here are from before that change
- The one missed answer was "Does meloxicam raise the risk of heart attack or stroke?". The emergency rules
  stopped it
- 6 statements were removed because a quote or number was not in the label
- Citing an expected section does not prove that every sentence is right. No person has judged these answers

These commands make paid calls:

```bash
uv run rxassist-evaluate-answers evaluation/questions-test.json --model claude-sonnet-5-6 \
  --pipeline workflow --judge --output answers.json --review review.csv
```

## Tools chosen by the assistant

24 questions with the expected tools, written before the first run. One run.

| | Result |
|---|---|
| Needed tools used, and no others | 22 of 24 |
| Right decision: answer, not in the labels, or personal | 24 of 24 |
| Mean cost and median time | $0.035, 6.7 s |

```bash
uv run python scripts/evaluate_assistant.py evaluation/questions-assistant.json --output out.json
```

## Speed

P95 in milliseconds. Each simulated person sends the next search as soon as the last one is answered.

| Search | 1 person | 5 people | 20 people | Per second, 20 people |
|---|---|---|---|---|
| At first | 188 | 410 | 1,958 | 13.5 |
| Repeated questions, with the Redis cache | 180 | 9.5 | 114 | 630 |
| New questions, reranking 8 passages instead of 20 | 117 | 227 | 857 | 30.6 |

- **The 94% gain is for repeated questions only**, drawn from 60. How often real visitors repeat a question
  is not known
- Reranking 8 passages is used only when a medication is named. In all labels, recall fell from 0.868 to
  0.780, so that still reads 20
- Several copies of the API on one laptop were not faster, so they were removed
- Each value comes from 5 to 7 seconds of requests

```bash
uv run python scripts/benchmark_api.py --only search "new searches" --seconds 7
```
