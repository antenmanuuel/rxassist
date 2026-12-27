# Architecture

The [README](../README.md#how-it-works) shows the whole system. This page shows the parts worth a closer look.

## Search

```mermaid
flowchart TD
    question([Question]) --> cache{Same search in Redis?}
    cache -->|yes| passages([Best passages with label, version and position])
    cache -->|no, or Redis is down| names[Find medication names]
    names -->|only their labels, if any| meaning[Meaning: pgvector, best 50 sections]
    names -->|only their labels, if any| words[Words: OpenSearch BM25, best 50 sections]
    meaning --> fusion[Reciprocal rank fusion]
    words --> fusion
    words -. OpenSearch down: skipped and reported .-> fusion
    fusion -->|best 8 or 20| read[Read text and versions from PostgreSQL]
    read --> rerank[Cross-encoder reranking]
    rerank -->|stored for an hour, if complete| passages
    passages -->|5| page([Search page])
    passages -->|8, only when asked| model[AI model: decision, statements, quotes]
    model --> check[Find every quote and number in its passage]
    check -->|only what passed| answer([Written answer with citations])
```

The reranker reads 8 passages when a medication is named, and 20 otherwise. Redis gets a hash of the
question, never the text, and the hash changes when labels are loaded.

## Written answers: LangGraph

Plain code decides everything except the wording.

```mermaid
flowchart TD
    start([Question]) --> understand[Understand: fixed rules, medication names, plan]
    understand -->|emergency, crisis or ask a doctor first| personal([Fixed reply, no model call])
    understand -->|an amount, but no medicine named| which([Asks which medicine, no model call])
    understand -->|symptom| write
    understand -->|one search for each part, in parallel| search[Search]
    search --> assess{Found something?}
    assess -->|no: wider search, once| search
    assess -->|yes, or already retried| gather[Gather the best 8 passages]
    gather -->|nothing found| abstain([Not in the labels, no model call])
    gather --> write[The model writes statements with quotes]
    write --> check{Code checks quotes and numbers}
    check -->|more removed than kept: write again, once| write
    check --> finish([Only checked statements are sent])
```

Claude writes by default. With another key it is GPT or Gemini, through the same steps and checks.
Before each call, its highest possible cost is reserved. A call that could pass the monthly limit
is never sent.

## Assistant: LangChain

The model chooses the steps, and code checks what comes back.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant C as Claude, GPT or Gemini
    participant M as MCP server, in the same process
    B->>A: POST /api/v1/assistant
    A->>A: Fixed rules: emergency, crisis, ask a doctor first
    alt A person has to help
        A-->>B: Fixed reply, no model call
    else
        loop At most 6 model calls and 8 tool calls
            A->>A: Reserve the highest possible cost
            A->>C: Question, tools and results so far
            C-->>A: Which tools to use, or the final statements
            A-->>B: The step it chose
            A->>M: Run the tool
            M-->>A: Label text, stores or versions
        end
        A->>A: Find every quote in the text that the tools returned
        A-->>B: Checked statements. Stores and dates come straight from the tools
    end
```

## Data

```mermaid
erDiagram
    labels ||--o{ label_versions : "is published as"
    label_versions ||--|{ products : covers
    label_versions ||--|{ sections : contains
    sections ||--o{ chunks : "is split into"
    products }o--o{ medications : "has active ingredient"
```

PostgreSQL is the source of truth. OpenSearch and Redis can be rebuilt from it. The stored original of a
label version never changes, and neither does its text, so a citation always leads to the same words. The one
exception is a mistake in the parser: after a fix, `rxassist-reparse` lists every stored version that would now be
read differently, and changes the text only with `--apply`. Run `rxassist-index` afterwards.

Questions, symptoms and locations are not stored or logged. A test sends rare words through every endpoint,
then looks for them in the logs, in every table and in Redis. LangSmith tracing stays off, even if a computer
switches it on.

## When something fails

| Failure | What the reader gets |
|---|---|
| The model is unavailable, or the spending limit is reached | The passages, without a written answer |
| OpenSearch is down | Search by meaning only, and a note that it is incomplete |
| Redis is down | The same results, more slowly |
| Not enough evidence | "The labels do not say", instead of an answer |
