# Phase 8: agentic AI with LangGraph

## In one paragraph

A written answer used to follow one fixed path: search once, Claude writes, code checks the
quotes. Phase 8 turns that path into a small graph of steps that can branch, run in parallel,
retry once and stop. Plain code makes every decision except the wording of the answer. The main
gain: a question about two medications now searches each one separately, so both labels reach
Claude. Comparison answers cited both labels 5 of 5 times, against 3 of 5 before.

## Words to know

- **Graph:** steps (nodes) joined by arrows (edges). LangGraph runs them in order.
- **State:** one typed record that every step reads. A step returns only the fields it changes.
- **Reducer:** how two updates to the same field are merged, for example two parallel searches
  adding their results to one list.
- **Conditional edge:** a function that looks at the state and says which step comes next.
- **`Send`:** starts the same step several times at once, each with its own input.
- **Recursion limit:** the most steps a run may take. It turns an endless loop into an error.

## The path of a question

```
understand ─┬─ emergency, crisis, ask first ──► fixed reply (no Claude)
            ├─ symptom ──► write (products already chosen by code)
            └─ medication question ──► one search per medication or part, in parallel
                                          │
                       empty result? ◄────┘  retry once with the medication's name
                                          │
                                       gather: passages in turns from each search
                                          │  nothing at all ──► "the labels do not say"
                                          ▼
                                       write (Claude) ──► check (code)
                                          ▲                 │ most statements rejected,
                                          └─────────────────┘ first time: write once more
```

## Where it is in the code

| What | Where |
|---|---|
| Limits: 2 drafts, 2 search rounds, 90 s, 20 s a search, 20 steps | `workflow/graph.py:48` |
| The state, with reducers for `found`, `attempts` and `round` | `workflow/graph.py:79` |
| Running the graph and streaming progress | `workflow/graph.py:120` |
| The graph itself: nodes and edges | `workflow/graph.py:142` |
| Safety rules, symptom check, finding medications, planning | `workflow/graph.py:168` |
| Parallel searches with `Send` | `workflow/graph.py:197`, `:211` |
| The one retry of an empty search | `workflow/graph.py:228` |
| Taking passages in turns from each search | `workflow/graph.py:242`, `planning.py:87` |
| Writing, checking, and the one rewrite | `workflow/graph.py:263`, `:284` |
| Planning functions, all plain code | `workflow/planning.py` |
| The checks shared with the old path | `generation/answers.py`, `review_draft` |

## Why each choice

- **Code decides, Claude writes.** Code is free, fast and gives the same result every time.
  The requirements ask to avoid model calls for routing. Claude is used where only a model
  can do the job: writing a readable answer from passages.
- **One search per medication.** One search for "warfarin and aspirin" returned passages
  from the warfarin label only. Searching each label separately and taking passages in turns
  guarantees both are read.
- **Hard limits.** An agent that can retry can also loop. Every loop here has a count, and the
  recursion limit stops anything the counts miss. It caught a real bug: the first version never
  moved to the second round and would have retried forever.
- **No score threshold.** A threshold looked safe on the development questions but would have
  declined "Does Zoloft lower sex drive?" in the validation set, because the label says
  "decreased libido". Measure on one set, check on another.
- **Same output as before.** The workflow returns the same `Answer`, so the API, page and
  tests did not change. The old path stays as the baseline in the evaluation.

## Tests

- 10 tests in `packages/core/tests/test_workflow.py`, with a fake Claude inside the test
  process: planning, taking turns, a comparison reading both labels, a rewrite after
  rejected quotes, the two-draft cap, declining a personal question without Claude, declining
  after an empty retry, and the symptom path.
- The API tests now run through the workflow.
- Measured with the real Claude on 76 questions; see `docs/benchmark-results.md`.

## What can go wrong

| Failure | What happens |
|---|---|
| Claude is down or the monthly limit is reached | The same failure messages as before |
| A search hangs | Stopped after 20 seconds |
| The whole run is slow | Stopped after 90 seconds |
| A step keeps looping | Stopped after 20 steps |
| Two medications, one label says nothing | Claude is told to say so, not to borrow the other label |

## Interview questions

1. Is this an agent? *It is a workflow with agent-like steps: it plans, searches in parallel,
   judges its evidence and retries. But code chooses each step, not the model. That keeps it
   testable and cheap.*
2. Why LangGraph and not plain Python? *Plain Python would work at this size. LangGraph gives
   parallel steps with merged results, progress streaming, step limits and a graph you can
   draw. The cost is a dependency and a new way of thinking.*
3. How do you know it is better? *Both versions ran on the same 76 questions with the same
   model. Comparison answers cited both labels 5 of 5 times instead of 3 of 5, and nothing got
   worse. The set is small, so it shows a direction, not a precise rate.*
4. How do you stop an agent from looping or overspending? *Counts on every loop, a recursion
   limit, timeouts, at most two Claude calls, and the spending limit checked before each call.*
5. What would you do next? *More comparison and two-part questions, reviewed by a person, and a
   second model checking support on the new answers.*
