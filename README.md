# RxAssist

Search, compare and verify public medication documentation in plain language, with
answers that link back to the original drug label.

> **Educational project.** RxAssist retrieves public documentation. It does not give
> medical advice and is not clinically validated, FDA approved or HIPAA compliant.

## What it does

- **Search in plain English** across 137 drug labels, by words and by meaning
- **Written answers** from Claude, where code finds every quote in the label before you see it
- **An assistant for questions with several parts**, such as "Compare the warnings of Advil and
  Tylenol, and where can I buy them near 60603?" It chooses its own steps and shows them
- **Compare labels** side by side, and see what changed between two versions of a label
- **Help with a symptom:** products whose label names it, the warnings to read first, and nearby CVS,
  Walgreens and Walmart stores. Emergencies get a number to call, not an answer
- **An MCP server** with 11 read-only tools, so assistants such as Claude can use the same labels

## Results

| What | Result | Measured on |
|---|---|---|
| Relevant sections found in the first five results | 85%, against 66% with keyword search | 54 questions |
| Search time, P95 | 117 ms for a new question, one at a time on a laptop | 60 questions |
| Answers that cite an expected section | 52 of 52. It declined 6 other answerable questions | 58 answerable questions |
| Questions it should not answer | 15 of 17 declined. Labels added later answer the other two | 17 questions |
| Right tools chosen by the assistant | 22 of 24 | 24 questions |
| P95 search time, 20 people at once | 114 ms for repeated questions, against 1,958 ms without the cache. New questions: 857 ms | 60 questions |
| Mean cost of an answer | $0.011, or $0.035 with the assistant | Same runs |

The question sets are small, written by Claude and not yet reviewed by a person. Embeddings alone find
as many sections as the full pipeline. See the [methods and limits](docs/benchmark-results.md).

## Status

In development. Phases 1 to 9 and the assistant are built. Search results are cached in
Redis. Next are limits for each
visitor and a deployment on AWS, then Kafka workers, evaluation and tracing. See the [roadmap](ROADMAP.md) and
[current progress](docs/current-progress.md).

## The problem

Drug labels are long, change over time, and differ by manufacturer and formulation.
Finding one fact, and proving which version of which label it came from, is slow. A
language model can answer quickly but may be wrong without showing it. RxAssist is
designed to retrieve the source first, answer only from it, and check each citation.

## Architecture

```mermaid
flowchart LR
    user([User]) --> web[Next.js web app]
    web --> api[FastAPI service]
    ai([AI assistant]) --> mcp[MCP server]
    api --> workflow[LangGraph workflow]
    api --> agent[LangChain assistant]
    agent --> mcp
    workflow --> services[Shared Python services]
    api --> services
    mcp --> services
    workflow --> claude[Claude API]
    agent --> claude
    services --> pg[(PostgreSQL + pgvector)]
    services --> search[(OpenSearch)]
    services --> redis[(Redis)]
    kafka[[Kafka]] --> workers[Label workers]
    workers --> pg
    workers --> search
    classDef planned stroke-dasharray: 5 5
    class kafka,workers planned
```

Dashed parts are planned. The core stays one application, because search, answers and comparison share
the same data and code. Only label processing moves to separate workers: it is slow, runs in the
background and can fail halfway.

Two ways to answer exist on purpose. The LangGraph workflow follows fixed steps and is cheaper. The
LangChain assistant lets Claude choose the steps, for questions that no fixed path covers.

- [System overview and diagram](docs/architecture/system-overview.md)
- [How a question becomes a list of passages](docs/architecture/hybrid-rag-pipeline.md)
- [Decision records](docs/decisions), such as
  [why there are two ways to answer](docs/decisions/0016-let-claude-choose-tools-with-langchain.md)

## Run it locally

Requires [uv](https://docs.astral.sh/uv/), Docker, Node.js 22.12 or newer and pnpm.

```bash
cp .env.example .env
docker compose up -d --wait
uv sync --all-packages
uv run alembic -c packages/core/alembic.ini upgrade head
uv run rxassist-ingest packages/core/seed-labels.txt --previous 1
uv run rxassist-ingest packages/core/pharmacy-labels.txt
uv run rxassist-index
uv run rxassist-stores
uv run uvicorn rxassist_api.main:create_app --factory --reload
```

In a second terminal:

```bash
cd frontend
pnpm install
pnpm dev
```

Open http://localhost:3000 for the app or http://localhost:8000/docs for the API docs.
`docker compose down` stops PostgreSQL, OpenSearch and Redis. Only the cache in Redis is lost. OpenSearch needs
about 1 GB of memory. Without it, search still works by meaning only. Without Redis, repeated searches are slower.

The first `rxassist-ingest` downloads 11 example labels from DailyMed, each with its previous
version if there is one. The second adds 126 common pharmacy products: name brands, the CVS,
Walgreens and Walmart versions, and low-cost generics that need a prescription. It takes about a
minute, because we send DailyMed at most two requests per second. `rxassist-index`
prepares them for search, and downloads the two search models the first time. `rxassist-stores`
loads the CVS, Walgreens and Walmart locations from All the Places, for "Use my location". All
are safe to run again.

Written answers and the assistant need a Claude API key in `.env`. With the default model, Sonnet
5.6, an answer costs about 1.2 cents, or about 4 cents for a symptom or with the assistant. Set `RXASSIST_ANSWER_MODEL` to use
another. Calls stop at a monthly limit of $5 unless you change it. Everything else works without a
key.

Configuration comes from environment variables; see [.env.example](.env.example).

## Run the public version

Builds two container images and starts everything behind nginx, which is the only part with a port. It
has limits for each visitor and no Claude key, so written answers are off.

```bash
docker compose -f infrastructure/compose.yml --env-file .env up -d --build
```

The site is at http://127.0.0.1:8088. Its database starts empty and is separate from the development one.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest                        # needs Docker
uv run pytest -m "not integration"   # quick, no Docker

cd frontend
pnpm lint && pnpm format:check && pnpm typecheck && pnpm test && pnpm build
```

To measure the search on the loaded labels:

```bash
uv run rxassist-evaluate evaluation/questions-dev.json evaluation/questions-validation.json
```

To use RxAssist from Claude Code or Claude Desktop, open http://localhost:3000/connect or see
the [MCP setup](docs/mcp-setup.md), [tools](docs/mcp-tools.md) and
[security](docs/mcp-security.md).

To compare Claude models on written answers, see the
[method](docs/benchmark-results.md#phase-6-written-answers). To measure which tools the assistant
chooses, see [this one](docs/benchmark-results.md#which-tools-the-assistant-chooses-2026-12-22). Both
make paid calls.

After changing the API, update the frontend types:

```bash
uv run python scripts/export_openapi.py
pnpm --dir frontend generate:api
```

## Official API and SDK Documentation

| Technology | Purpose | Documentation | Version |
|---|---|---|---|
| FastAPI | HTTP API | [Docs](https://fastapi.tiangolo.com/) | 0.168.4 |
| Next.js | Web app | [Docs](https://nextjs.org/docs) | 16.5.3 |
| PostgreSQL | Database | [Docs](https://www.postgresql.org/docs/18/) | 18 |
| pgvector | Vector search in PostgreSQL | [Docs](https://github.com/pgvector/pgvector) | 1.0.0 |
| SQLAlchemy | Database access | [Docs](https://docs.sqlalchemy.org/) | 2.1.10 |
| Alembic | Migrations | [Docs](https://alembic.sqlalchemy.org/) | 1.20.1 |
| OpenSearch | BM25 word search | [Docs](https://docs.opensearch.org/) | 3.10.1 |
| Redis | Cache for slow searches | [Docs](https://redis.io/docs/latest/) | 8.12.2 |
| Sentence Transformers | Runs both search models | [Docs](https://www.sbert.net/) | 6.3.0 |
| BGE small English v1.5 | Embedding model | [Model card](https://huggingface.co/BAAI/bge-small-en-v1.5) | |
| Claude API | Written answers | [Docs](https://platform.claude.com/docs) | Sonnet 5.6 |
| Anthropic Python SDK | Claude API client | [Docs](https://platform.claude.com/docs/en/cli-sdks-libraries/overview) | 2.23.0 |
| LangGraph | The fixed steps of a written answer | [Docs](https://docs.langchain.com/oss/python/langgraph/overview) | 1.3.5 |
| LangChain | The assistant that chooses its own tools | [Docs](https://docs.langchain.com/oss/python/langchain/overview) | 1.7.1 |
| MCP Python SDK | Tools for AI assistants | [Docs](https://py.sdk.modelcontextprotocol.io/) | 2.4.0 |
| Pydantic Settings | Configuration | [Docs](https://docs.pydantic.dev/) | 2.16.4 |
| DailyMed web services | Source of drug labels | [Docs](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm) | v2 |
| RxNorm API | Medication name matching | [Docs](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html) | |
| openFDA drug label API | Planned supplementary source | [Docs](https://open.fda.gov/apis/drug/label/) | |

Limits, licensing and the date each was checked are in
[official references](docs/official-references.md).
