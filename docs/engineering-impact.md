# Engineering impact

What was achieved, how it was measured and what proves it. Every number is measured or counted.
What has no number yet says so. Methods and full tables are in
[benchmark results](benchmark-results.md).

Update this file at the end of each phase.

## Numbers so far

Counted on 2026-12-22 on the running system, unless a source is named.

| What | Value | Source |
|---|---|---|
| Labels (documents) | 137, in 147 stored versions | Database |
| Label sections / searchable passages | 4,392 / 6,402 | Database |
| Medications (active ingredients) / products | 88 / 300 | Database |
| Stores | 19,750 | Database |
| Database tables | 10, without the migration table | Database |
| REST endpoints | 15 | API schema |
| MCP tools / resources / prompts | 11 / 5 / 6 | `test_reference.py` |
| Evaluation questions | 100: 30 development, 30 validation, 10 safety, 6 comparison, 24 tool choice | `evaluation/` |
| Automated tests | 395: 292 Python, 103 frontend | Test runs |
| Python test coverage | 88%, lines and branches together, without the test files | `pytest --cov --cov-branch` |
| Recall@5 / MRR@5, 137 labels, 54 questions | 0.847 / 0.932 | Search results of 2026-12-22, fewer passages |
| Citation: answers citing an expected section | All, 3 models, 70 questions | Phase 6 results |
| Faithfulness: statements judged fully supported | 97% (155 of 159), Sonnet | Phase 6 results, judged by Claude |
| Unsupported statements | 0 of 159, Sonnet. The other 4 were partly supported | Same |
| Mean cost of an answer | $0.012, Sonnet | Phase 6 results |
| Tool selection: right tools / right decision | 22 of 24 / 24 of 24 | Assistant results |
| Claude use so far | 748 calls, 2.57 million input and 307,000 output tokens, $11.11 | Spending ledger |

**Not measured yet:** Kafka latency and ingestion throughput (Phase 10), the effect of several API
copies (Phase 11), answer completion rate and error rates
(Phases 13 and 14), recovery time (Phase 14), frontend test coverage.

## Improvements with a before and after

Each starts with one sentence in the form "accomplished X, as measured by Y, by doing Z".

### 1. Better passages in the first five results (Phase 5)

Improved label search, as measured by Recall@5 of 85% instead of 66% with keyword search on 54
questions and 137 labels, by combining embeddings and BM25 with rank fusion and reranking.

| | |
|---|---|
| Problem | Word search misses sections that use other words, such as "NSAIDs" for ibuprofen |
| Before | PostgreSQL full-text search with the medication filter: Recall@5 0.664, MRR@5 0.773 |
| Change | BM25 in OpenSearch and embeddings in pgvector, joined with Reciprocal Rank Fusion, then a cross-encoder reranker. The same medication filter |
| After | Recall@5 0.852, MRR@5 0.926 |
| Difference | Recall +0.188, MRR +0.153 |
| Method | 54 answerable questions from both sets, 137 labels, one run on 2026-12-22. In Phase 5, with 11 labels and 53 questions, it was 0.710 and 0.872 |
| Tradeoff | A median of about 160 ms instead of 6 to 7 ms, one more service and a second local model |
| Limits | The gain in recall comes from embeddings: alone, with the filter, they also reach 0.852, with MRR@5 0.906. The expected sections were chosen from the first 11 labels, so correct sections in newer labels count as wrong for every method. Both sets were used to choose the method, and Claude wrote them without a person's review |
| Evidence | `evaluation/results/2026-12-22-search-137-labels.json`, `2026-12-21-phase-5.json`, [decision 7](decisions/0007-rerank-combined-results.md) |

Since then the reranker reads 8 instead of 20 passages for a named medication ([decision 19](decisions/0019-rerank-fewer-passages.md)):
Recall@5 0.847, MRR@5 0.932, median about 74 ms.

With 137 labels, a correct section is still in the first five for 50 of 53 questions, 51 before.

### 2. Comparison answers that use both labels (Phase 8)

Made comparison answers use both labels, as measured by 5 of 5 answers citing both instead of 3 of 5,
by building a LangGraph workflow that searches each medication separately.

| | |
|---|---|
| Problem | One search for two medications often returned passages from only one label |
| Before | Fixed steps: 3 of 5 comparison answers cited both labels |
| Change | A LangGraph workflow that plans one search for each medication, runs them in parallel and takes passages in turns |
| After | 5 of 5 |
| Difference | 2 more of 5. Too few to state as a percentage |
| Method | The same 76 questions, model and effort for both versions, one run each |
| Tradeoff | A new dependency and more moving parts. Cost ($0.011) and median time (3.3 s) did not change |
| Limits | A very small set, not reviewed by a person. Answers vary between runs |
| Evidence | `evaluation/results/2026-12-21-phase-8.json`, [decision 13](decisions/0013-answer-through-a-bounded-workflow.md) |

### 3. Half the cost for each answer (Phase 6)

Halved the cost of an answer, as measured by $0.012 instead of $0.025 with 97% of statements judged
fully supported (98% before), by comparing three Claude models on 70 questions.

| | |
|---|---|
| Problem | Claude Opus 5.6, the first default, cost more than the task seemed to need |
| Before | $0.025 an answer, 98% of statements judged fully supported |
| Change | Compared three models on the same passages, instructions and checks. The user chose Sonnet 5.6 |
| After | $0.012 an answer, 97% judged fully supported |
| Difference | 52% lower cost. 49 instead of 51 of 53 answerable questions answered |
| Method | 70 questions for each model; code counts, and Opus judges support |
| Tradeoff | Haiku costs $0.0006, but 93% of its statements were fully supported |
| Limits | The judge is also Claude. The difference in quality between Opus and Sonnet is within chance |
| Evidence | `evaluation/results/2026-12-21-phase-6.json` |

### 4. Repeated searches under load (Phase 11)

Cut P95 latency of repeated searches with 20 people from 1,958 to 114 ms by adding a Redis cache.

| | |
|---|---|
| Problem | The reranking model scores one search at a time, so searches wait for each other |
| Before | P95 1,958 ms, 13.5 searches per second |
| Change | Results kept for an hour in Redis. Keys include the label and model versions, and one caller computes while the others wait |
| After | P95 114 ms, 630 searches per second |
| Difference | 94% lower P95 for repeated questions. None worth naming for new questions (1,880 ms) |
| Method | 60 questions chosen at random by 20 simulated people without pauses, on one laptop. 5 seconds before, 7 after |
| Tradeoff | One more service, and results can be up to an hour old if clearing fails |
| Limits | Close to the best case, because only 60 different questions are asked. Real repetition is not known |
| Evidence | `evaluation/performance/`, [decision 18](decisions/0018-cache-slow-searches-in-redis.md) |

### 5. New searches under load (Phase 11)

More than doubled new searches per second, from 13.9 to 30.6 with 20 simulated people, and cut their P95
latency by 54%, from 1,880 to 857 ms, by reranking 8 instead of 20 passages when a medication is named.
Recall@5 went from 0.852 to 0.847. Evidence: `evaluation/performance/2026-12-22-copies.json`,
[decision 19](decisions/0019-rerank-fewer-passages.md). One laptop, one run.

## Built and checked, without a before and after

| Accomplishment | Checked by |
|---|---|
| Every statement in an answer needs a quote that code finds in the label. Others are removed before the reader sees them | 1 to 2 statements removed for each model in Phase 6 |
| All 17 unanswerable and safety questions were declined by each model in Phase 6 | Phase 6 results. Phase 8 declined 15 of 17, because labels added later answer the other two |
| Loading is safe to repeat: a second run added nothing | 21 of 21 versions reported unchanged in Phase 3 |
| Search keeps working when OpenSearch is down, and says so | Stopped it on the running system: an answer in 0.17 s |
| The API recovers by itself after a database outage | Stopped and started the database. The time was not measured |
| A spending limit reserves the highest possible cost before each call | It stopped an evaluation that came too close to the limit |
| A LangChain assistant answers questions with several parts by choosing among 8 MCP tools | Right tools for 22 of 24 questions, which were written before the first run |
| MCP tools cannot change data, in our code or in PostgreSQL | Tests, and read-only connections |
| Search survives the crash of one of three API copies | 686 searches, none failed, the slowest took 2.2 seconds. More copies on one laptop are not faster ([decision 20](decisions/0020-several-copies-of-the-api.md)) |
| Questions do not reach the logs | Tests, and reading the logs of the production build |

## Resume bullets

The user's chosen style: action verb, what was built and with which technology, purpose, then the
measured result. They hold only what is true today. The final versions come in Phase 16.

- Built a full-stack medication search platform using Next.js, TypeScript, FastAPI, PostgreSQL, and
  Redis, cutting P95 latency of repeated searches by 94% with 20 simulated concurrent users
- Developed a hybrid RAG pipeline using pgvector, OpenSearch BM25, Reciprocal Rank Fusion, and
  cross-encoder reranking, reducing relevant label sections missed in the top 5 results by 54% compared
  with keyword search
- Mitigated hallucination risk with a LangGraph workflow that verifies every quote in code, with 100% of
  52 benchmark answers citing an expected source section, and reduced cost per answer by 52% through
  Claude model evaluation
- *Distributed systems: written after Kafka is built and measured (Phase 10)*
- Automated multi-step medication research by engineering an 11-tool MCP server and a LangChain agent,
  achieving correct tool selection on 22 of 24 benchmark questions and validating the platform with 395
  automated tests

Know these limits before using them:

- The 94% is for repeated questions only: 60 questions, simulated people, one laptop. A new question
  with 20 people still takes 0.86 seconds at P95. Say "repeated searches", never "searches"
- The 54% is the same result as Recall@5 from 66% to 85% on 54 questions: the missed share fell from
  33.6% to 15.4%. Embeddings alone reach slightly more, 85.2%; reranking only improves the order a little
- "100% of 52" are the answers of the Phase 8 workflow to answerable questions. It means that each cites
  at least one expected section, not that every sentence is right. It declined 6 other answerable ones.
  The steps before LangGraph also reached 100%, so LangGraph is not the cause
- The 52% compares Claude Sonnet with Claude Opus in Phase 6, before the LangGraph workflow. Sonnet
  answered 49 of 53 answerable questions and Opus 51
- The 22 of 24 is one run on questions that Claude wrote. The agent is offered 8 of the 11 tools
- The 97% of statements judged fully supported is left out: Claude was the judge. Measure it again in
  Phase 13
- GitHub Actions can be named only after Phase 15
