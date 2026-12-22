# 13. Answer through a bounded LangGraph workflow

Date: 2026-12-21. Status: proposed. To be accepted or rejected after the measurement below.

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
    safety -->|emergency, crisis, ask first, dose or diagnosis| fixed([Fixed reply, no model call])
    safety --> intent[Intent: code]
    intent -->|symptom| symptom[Products for a symptom: code]
    intent --> resolve[Find medications: code]
    resolve --> plan[Plan searches: code]
    symptom --> plan
    plan -->|one task per medication or part, in parallel| retrieve[Hybrid search]
    retrieve --> assess[Assess evidence: code]
    assess -->|too weak, first time| refine[Widen the search: code]
    refine --> retrieve
    assess -->|too weak again| abstain([Say the labels do not say])
    assess -->|comparison| compare[Line up label sections: code]
    assess --> generate[Write the answer: Claude]
    compare --> generate
    generate --> verify[Check quotes, numbers, doses, coverage: code]
    verify -->|too many statements removed, first time| generate
    verify --> final([Checked answer])
    verify -->|nothing left| abstain
```

- **State.** One typed state: question, intent, medications, plan, passages per task, decision,
  statements, problems, counters and spending. Nodes return only the fields they change.
- **Parallel searches.** The plan makes at most 4 tasks, each searching only its medication's
  labels. LangGraph `Send` runs them at the same time.
- **Evidence assessment.** Code checks that each task found passages above the reranker
  threshold, and that each medication in a comparison has at least one.
- **Refinement.** One retry only: search all sections of the medication's labels instead of the
  closest ones, or drop a filter. Never more than 2 search rounds.
- **Verification.** The checks that exist today: each quote is found in its passage, numbers
  match, doses are removed, every product of a symptom answer is covered. If over half the
  statements fail, Claude writes once more; otherwise the failed ones are removed.
- **Limits.** At most 2 Claude calls and 8 searches per question, a LangGraph recursion limit,
  60 seconds in total, and the monthly spending limit checked before every call. Closing the page
  cancels the run.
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

## Consequences

- More moving parts. Each node gets unit tests, and the graph gets tests with a fake Claude.
- A comparison or two-part answer can cost up to two calls.
- If the workflow is not better on these questions, the decision is rejected and the record says
  why.
