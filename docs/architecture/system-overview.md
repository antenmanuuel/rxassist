# System overview

Status on 2026-12-22: labels are loaded from DailyMed and RxNorm by a command, stored in
PostgreSQL, searched by words and by meaning together, and shown in the web app through
the API. Claude writes answers from the passages found, and code checks each quote. AI assistants
read the same labels through an MCP server. The [retrieval pipeline](hybrid-rag-pipeline.md) has its own diagram.

Added after Phase 7: over-the-counter labels, fixed rules that list products for a symptom with
their warnings, and the closest stores from a copy of public store locations. Written answers use
Sonnet 5.6 by default. Everything drawn with a dashed border is planned. openFDA is not used yet.

## Target architecture

```mermaid
flowchart LR
    user([User]) --> web[Next.js web app]
    assistant([AI assistant]) --> mcp[MCP server]
    web --> api[FastAPI service]

    subgraph shared [Shared Python services]
        meds[Medication lookup]
        retrieval[Hybrid retrieval]
        evidence[Evidence and citation checks]
        symptoms[Symptom rules]
        stores[Nearby stores]
    end

    api --> orchestration[LangGraph workflow]
    evidence --> claude
    api --> shared
    api -- readiness check --> pg
    api -- forms on the connect page --> mcp
    api --> agent[LangChain assistant]
    agent -- tools --> mcp
    agent --> claude
    orchestration --> shared
    orchestration --> claude[Claude API]
    mcp --> shared
    mcp -. medication names .-> sources

    shared --> pg[(PostgreSQL + pgvector)]
    shared --> search[(OpenSearch)]
    shared --> cache[(Redis)]

    sources[DailyMed, RxNorm, openFDA] --> ingest[Ingestion]
    ingest --> pg
    places[All the Places store list] --> storeload[Store loader]
    storeload --> pg
    ingest --> kafka[[Kafka]]
    kafka --> workers[Processing workers]
    workers --> pg
    workers --> search

    classDef planned stroke-dasharray: 5 5
    class cache,kafka,workers planned
```

## Responsibilities

| Component | Owns | Does not do |
|---|---|---|
| Next.js | Rendering and interaction | Business logic, database access, API keys |
| FastAPI service | HTTP contracts, validation, limits | Retrieval or parsing logic |
| MCP server | Tool contracts for AI assistants, also run by the API for the forms on `/connect` | Its own copy of retrieval logic |
| Shared services | Medication, retrieval, evidence, symptom and store rules | Knowing whether HTTP or MCP called them |
| Symptom rules | Emergency and "ask first" checks, products labeled for a symptom, danger signs copied from labels | Choosing a product or giving a dose |
| Nearby stores | Closest CVS, Walgreens and Walmart from the browser's location, or a ZIP code over MCP | Stock, prices or opening hours |
| LangGraph workflow | Order of steps, limits, abstention | Checks that plain code can do |
| LangChain assistant | Letting Claude choose among 8 MCP tools, within fixed limits | Safety rules, quote checks, store addresses and dates |
| Ingestion and workers | Fetching, parsing, chunking, indexing | Serving users |
| PostgreSQL | The source of truth | |
| OpenSearch, Redis | Copies that can be rebuilt from PostgreSQL | Holding data that exists nowhere else |

## Two paths

**Answering a question (synchronous).** A person is waiting, so the request runs
over HTTP: resolve the medication, retrieve passages, draft an answer, verify the
citations, then respond. Progress is streamed; the answer is final only once its
citations have been checked.

**Asking about a symptom (synchronous).** Fixed rules come first. Emergency or crisis words,
or a mention of a child, pregnancy, breastfeeding or a condition such as liver disease, get a
fixed reply and no model call. Otherwise
the products whose labels list the symptom are shown with their warnings, and the closest stores
if the reader shares a location. A written answer, if asked for, must cover every product and
gives no doses. The browser sends the location to our API only; it is not stored or logged.

**Updating documents (asynchronous, from Phase 10).** Nobody is waiting, and the
work is slow and can fail halfway. Events go through Kafka so workers can retry
and scale separately. Until then ingestion is synchronous, which provides the
baseline that Kafka will be compared with.

## Stored data (implemented)

```mermaid
erDiagram
    labels ||--o{ label_versions : "is published as"
    label_versions ||--|{ products : covers
    label_versions ||--|{ sections : contains
    sections ||--o{ chunks : "is split into"
    products }o--o{ medications : "has active ingredient"
    labels {
        uuid set_id UK "same across versions"
    }
    label_versions {
        int version "unique per label"
        text category "prescription or otc"
        date effective_date
        bytes source_xml "original document"
        text content_hash "SHA-256"
    }
    products {
        text ndc
        text dosage_form
        text strength
    }
    sections {
        int position "document order"
        text loinc_code
        text number
        text text
    }
    chunks {
        int start_offset "place in the section text"
        int end_offset
        vector embedding "384 numbers"
        tsvector search_vector "word list"
        text index_version "model and passage size"
    }
    medications {
        text rxcui UK "RxNorm ingredient"
        text_array brand_names "products with only this ingredient"
    }
    model_calls {
        text purpose
        text model
        text outcome
        numeric cost_usd "highest possible cost until the call ends"
    }
    ingestion_attempts {
        uuid set_id
        text status "stored, unchanged or failed"
        text error
    }
    stores {
        text chain "unique with source_id"
        text source_id
        text name
        text address
        text phone
        text website
        float latitude
        float longitude
    }
```

Stored versions are never changed; see
[decision 5](../decisions/0005-store-immutable-label-versions.md). `ingestion_attempts`
has no foreign key, because an attempt can fail before a label exists. `model_calls` holds
costs only, never a question or an answer. `chunks` can always
be rebuilt from `sections`; see
[decision 6](../decisions/0006-measure-two-simple-searches-first.md). `stores` stands alone and is
replaced as a whole when the list is loaded again; see
[decision 12](../decisions/0012-find-stores-in-our-own-copy.md).

## Request sequence: written answer (implemented)

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant P as PostgreSQL
    participant C as Claude
    B->>A: POST /api/v1/answers (through Next.js)
    A-->>B: searching
    A->>P: Find the eight best passages
    A-->>B: writing
    A->>P: Reserve the highest possible cost
    alt Within the monthly limit
        A->>C: Question and passages
        C-->>A: Decision, statements, quotes
        A->>P: Record the real cost
        A-->>B: checking
        A->>A: Find every quote and number in its passage
        A-->>B: Checked statements only
    else Limit reached, or Claude unavailable
        A-->>B: failed, with a reason
    end
```

The passages come from a separate search request, so they stay on the page whatever happens
here. See [decision 8](../decisions/0008-check-every-quote-in-code.md).

## Request sequence: symptom question (implemented)

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant P as PostgreSQL
    participant C as Claude
    B->>A: POST /api/v1/suggestions
    A->>A: Fixed rules: emergency, crisis, child, pregnancy, conditions
    alt Needs a doctor or help now
        A-->>B: Fixed reply, no products, no model call
    else Products may help
        A->>P: OTC labels whose uses list the symptom
        A-->>B: Products, warnings, danger signs from the labels
        B->>A: POST /api/v1/stores/nearby (location shared by the reader)
        A->>P: Closest stores by distance
        A-->>B: Stores and miles, stock unknown
        opt Reader asks for a written answer
            B->>A: POST /api/v1/answers
            A->>C: Question, label passages, product list
            C-->>A: One entry per product, with quotes
            A->>A: Check quotes, drop doses, check every product is covered
            A-->>B: Checked statements
        end
    end
```

See [decision 11](../decisions/0011-list-products-for-a-symptom.md). The MCP tools
`find_otc_options` and `find_nearby_stores` call the same services.

## Request sequence: system status (implemented)

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js server
    participant A as FastAPI
    participant P as PostgreSQL
    B->>N: GET /status
    N-->>B: Prerendered page with a loading message
    N->>A: GET /ready
    A->>P: Is the vector extension installed?
    alt Database answers
        P-->>A: Version
        A-->>N: 200 ready
    else Database is down or takes over 2 seconds
        A-->>N: 503 not_ready, database unreachable
    end
    N-->>B: Status is streamed into the same response
```

`/health` answers whether the process is running and never touches the database.
`/ready` answers whether it can do useful work. If the API itself does not respond,
the page says so and does not guess the state of the database.

## Failure handling

The Claude, OpenSearch and evidence rows are implemented.

| Failure | Behavior |
|---|---|
| Claude unavailable | Show the retrieved source passages without a generated answer (implemented) |
| OpenSearch unavailable | Search by meaning only, clearly labelled (implemented) |
| Redis unavailable | Read from PostgreSQL, more slowly |
| New label version fails to process | Keep serving the last complete version |
| Not enough evidence | Say so instead of answering (implemented) |
| Location refused or unavailable | Explain how to allow it, and offer map links (implemented) |
| No store within 50 miles | Say so, and keep the product list (implemented) |

## Explaining it in an interview

Draw it in this order: the two callers, the shared services between them, the
database under them, then the ingestion path on the side. For symptoms, stress that fixed rules
run before any model, and that the model can only describe labels already chosen by code. Finish with one failure
and what the user sees. The main point is that both entry points use the same
services, so the same request should return the same evidence.
