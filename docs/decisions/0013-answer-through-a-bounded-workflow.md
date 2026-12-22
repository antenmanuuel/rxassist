# 13. Answer through a bounded LangGraph workflow

Date: 2026-12-21. Status: accepted on 2026-12-21, after the measurement in
[benchmark results](../benchmark-results.md): the same or better on every measure, and comparison
answers cited both labels 5 of 5 times instead of 3 of 5.

## Context

A written answer runs fixed steps: one search, one Claude call, then code checks every quote.
That works for one question about one medication. It works less well for:

- comparisons, such as "How do the warfarin and aspirin labels describe bleeding?", where one
  search for both names can return passages from only one label
- questions in two parts, such as "What does the metformin label say about alcohol and about
  kidney problems?"
- searches that find nothing useful the first time, which today end in "the labels do not say"

Phase 8 asks for a LangGraph workflow with planning, tool choice, evidence assessment, comparison,
verification and abstention, under typed state and hard limits. It also asks to avoid model
calls where code can decide.

## Decision

Replace the fixed steps with a LangGraph `StateGraph`. Most steps are plain code. Claude writes
the answer, as now. Every other step is code unless a measurement shows a model does better.

```mermaid
flowchart TD
    start([Question]) --> validate[Validate input: code]
    validate --> safety[Safety rules: code]
    safety -->|emergency, crisis, ask first| fixed([Fixed reply, no model call])
    safety --> intent[Intent: code]
    intent -->|symptom| symptom[Products for a symptom: code]
    intent --> resolve[Find medications: code]
    resolve --> plan[Plan searches: code]
    symptom --> generate
    plan -->|one task per medication or part, in parallel| retrieve[Hybrid search]
    retrieve --> assess[Assess evidence: code]
    assess -->|nothing found, first time| refine[Name the medication in the search: code]
    refine --> retrieve
    assess --> gather[Take passages in turns from each search: code]
    gather -->|nothing found| abstain([Say the labels do not say])
    gather --> generate[Write the answer: Claude]
    generate --> verify[Check quotes, numbers, doses, coverage: code]
    verify -->|most statements removed, first time| generate
    verify --> final([Checked answer])
```

- **State.** One typed state: question, intent, medications, plan, passages per task, decision,
  statements, problems, counters and spending. Nodes return only the fields they change.
- **Parallel searches.** The plan makes at most 4 tasks, each searching only its medication's
  labels. LangGraph `Send` runs them at the same time.
- **Evidence assessment.** Code checks that each task found passages. A reranker score
  threshold was planned, but no score separated answerable from unanswerable questions (see
  below), so only an empty search counts as weak and Claude decides the rest.
- **Refinement.** One retry only: search all sections of the medication's labels instead of the
  closest ones, or drop a filter. Never more than 2 search rounds.
- **Verification.** The checks that exist today: each quote is found in its passage, numbers
  match, doses are removed, every product of a symptom answer is covered. If over half the
  statements fail, Claude writes once more; otherwise the failed ones are removed.
- **Limits.** At most 2 Claude calls and 8 searches per question, a recursion limit of 20 steps,
  20 seconds for each search, 90 seconds in total (two Sonnet calls can take 40), and the monthly
  spending limit checked before every call. Closing the page cancels the run.
- **Symptoms.** The products are already chosen by code, so a symptom question goes straight
  to writing, without a search.
- **Progress.** Nodes send short statuses ("Identifying medication", "Searching documentation",
  "Comparing labels", "Verifying citations") through LangGraph's custom stream. The model's
  reasoning is never shown.
- **Same services.** The graph calls the shared retrieval, symptom and verification code. The API
  and MCP keep their contracts.

## Alternatives

- **Keep the fixed steps.** Simplest and cheapest, and already measured. It stays as the
  baseline, and stays in place if the workflow does not do better.
- **Let Claude choose the tools in a loop.** Flexible, but each choice costs a call and is harder
  to test, and the order of safety checks would depend on the model.
- **Plain Python functions instead of LangGraph.** Possible for a graph this small. LangGraph
  gives parallel branches, streaming, recursion limits and a drawable graph, and the project
  asks to learn it.
- **A Claude planner.** Only if code planning misses parts of real questions in the measurement.

## How it is judged

Run the current steps and the workflow on the development and validation questions, plus new
comparison and two-part questions. The held-out test set is not used. Compare:

- questions answered, and answers citing an expected section
- unanswerable and safety questions declined
- statements removed by our checks, and judged support
- time and cost per answer

Estimated cost of the comparison: about 2 dollars with Sonnet 5.6, within the monthly limit.

## Measured while building

The best reranker score of each planned search, for the 30 development questions: the 4
unanswerable ones scored -4.15 to 0.11, and 2 answerable ones scored lower than 0.11 (-2.4 and
-3.5). A threshold of -3.0 lost no answerable development question. On the 30 validation
questions it would have declined "Does Zoloft lower sex drive?", which the label answers with
"decreased libido", and declined no unanswerable question. Wording that differs from the label
lowers the score, so a fixed threshold is not used.

## Consequences

- More moving parts. Each node gets unit tests, and the graph gets tests with a fake Claude.
- A comparison or two-part answer can cost up to two calls.
- If the workflow is not better on these questions, the decision is rejected and the record says
  why.
