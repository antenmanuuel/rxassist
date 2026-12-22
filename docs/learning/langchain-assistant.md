# The assistant that chooses its own tools

## In one paragraph

The Phase 8 workflow follows steps that we wrote. This assistant decides for itself: Claude reads
the question, picks from our MCP tools, looks at what comes back, and picks again until it can
answer. LangChain runs that loop. Our code keeps the safety rules, the limits and the quote check.

## Words to know

- **LangChain:** a library of parts for AI apps, such as agents, tools and middleware.
- **LangGraph:** the library below it that runs steps as a graph. `create_agent` builds a LangGraph.
- **LangSmith:** a separate online service for traces. We do not use it.
- **Agent loop:** ask the model, run the tools it names, give it the results, repeat.
- **Middleware:** code that wraps each step of the loop, for example to check a budget.
- **Artifact:** a tool result kept for our code and not sent to the model.

## The path of a question

```
question ──► fixed rules ── emergency ──► who to call (no Claude)
                │
                ▼
        ┌──► Claude ── asks for tools ──► MCP server ──► results ──┐
        │      │                                                  │
        │      └── ready ──► statements with quotes               │
        └─────────────────────────────────────────────────────────┘
                              │
                              ▼
          our code: is each quote in a result of this run?
                              │
                              ▼
              answer + stores and dates copied from results
```

## Where it is in the code

| What | Where |
|---|---|
| The loop, its limits and instructions | `packages/agent/src/rxassist_agent/assistant.py` |
| MCP tools as LangChain tools | `tools.py` in the same folder |
| The budget before each call | `spending.py`, class `Meter` |
| Finding a quote's label section | `evidence.py` |
| The measurement | `evaluation.py`, `scripts/evaluate_assistant.py` |
| Web address and page | `services/api/.../assistant.py`, `frontend/src/components/tool-assistant.tsx` |

## Workflow or agent?

| | Workflow (Phase 8) | Agent (this one) |
|---|---|---|
| Who chooses the steps | Our code | Claude |
| Best for | One kind of question, many times | Questions with several parts |
| Same steps every time | Yes | No |
| Mean cost | $0.011 | $0.035 |

## What the security review found

An automated review found three real mistakes in the first version. All are fixed and tested:

1. A reply that broke off halfway counted as free, although it can be billed.
2. The filter against doses only worked if Claude chose the symptom tool. Safety must not depend
   on what a model decides.
3. When the symptom tool said "this needs a person", the run went on.

## Interview questions

1. How is this different from your LangGraph workflow? *There, code picks each step. Here the model
   does. I kept both, because the workflow is cheaper and predictable for the common case.*
2. How do you know it picks the right tools? *24 questions with expected tools, written and
   committed before the first run. 22 of 24 were right, and the decision was right in all 24. I
   wrote down both misses and did not tune the prompt to them.*
3. How do you stop it from running forever or spending too much? *At most 6 model calls and 8 tool
   calls, a time limit, no tools in the last call, and a budget check before each call.*
4. How do you stop made-up facts? *Each statement needs a word-for-word quote from a tool result of
   this run. Addresses and dates never come from the model.*
5. Why not the official MCP adapter? *It needs an older MCP version. A small bridge was safer than
   downgrading the server.*
