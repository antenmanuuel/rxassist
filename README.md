# RxAssist

Search, compare and verify public medication documentation in plain language, with
answers that link back to the original drug label.

> **Educational project.** RxAssist retrieves public documentation. It does not give
> medical advice and is not clinically validated, FDA approved or HIPAA compliant.

## Status

In early development. Working today: loading real drug labels from DailyMed with their
version history, finding a medication by name, reading any stored label version,
searching inside labels with a plain question, and answers written by Claude in which every
quote has been found in the label. An MCP server gives AI assistants eleven read-only tools for
the same labels. Common over-the-counter products are included: a question such as "I have a
headache" lists products whose label names that use, with warnings and links to stores. See the
[roadmap](ROADMAP.md) and
[current progress](docs/current-progress.md).

Search combines BM25 and embeddings and reorders the results with a cross-encoder. On 53
answerable test questions it had a correct section in its first five results for 50, with 137
labels loaded. The sets
are small and not yet reviewed by a person; see the
[method and limits](docs/benchmark-results.md).

On the same questions, when 11 labels were loaded, Claude Opus 5.6 answered 51, always citing an expected section, and
declined all 17 questions that it should not answer. A second Claude check found 188 of 191
statements fully supported by their sources and none unsupported.

## The problem

Drug labels are long, change over time, and differ by manufacturer and formulation.
Finding one fact, and proving which version of which label it came from, is slow. A
language model can answer quickly but may be wrong without showing it. RxAssist is
designed to retrieve the source first, answer only from it, and check each citation.

## Architecture

The web API and the MCP server for AI assistants share the same retrieval and
verification services, backed by PostgreSQL and OpenSearch. Document processing will move to Kafka
workers once there is a synchronous baseline to compare with.

- [System overview and diagram](docs/architecture/system-overview.md)
- [How a question becomes a list of passages](docs/architecture/hybrid-rag-pipeline.md)
- [Decision records](docs/decisions)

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
`docker compose down` stops PostgreSQL and OpenSearch and keeps their data. OpenSearch needs
about 1 GB of memory. Without it, search still works by meaning only.

The first `rxassist-ingest` downloads 11 example labels from DailyMed, each with its previous
version if there is one. The second adds 126 common pharmacy products: name brands, the CVS,
Walgreens and Walmart versions, and low-cost generics that need a prescription. It takes about a
minute, because we send DailyMed at most two requests per second. `rxassist-index`
prepares them for search, and downloads the two search models the first time. `rxassist-stores`
loads the CVS, Walgreens and Walmart locations from All the Places, for "Use my location". All
are safe to run again.

Written answers need a Claude API key in `.env`, and cost about 1.2 cents each with the
default model, Sonnet 5.6, and about 4 cents for a symptom. Set `RXASSIST_ANSWER_MODEL` to use
another. Calls stop at a monthly limit of $5 unless you change it. Everything else works without a
key.

Configuration comes from environment variables; see [.env.example](.env.example).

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
[method](docs/benchmark-results.md#phase-6-written-answers). It makes paid calls.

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
| Sentence Transformers | Runs both search models | [Docs](https://www.sbert.net/) | 6.3.0 |
| BGE small English v1.5 | Embedding model | [Model card](https://huggingface.co/BAAI/bge-small-en-v1.5) | |
| Claude API | Written answers | [Docs](https://platform.claude.com/docs) | Sonnet 5.6 |
| Anthropic Python SDK | Claude API client | [Docs](https://platform.claude.com/docs/en/cli-sdks-libraries/overview) | 2.23.0 |
| MCP Python SDK | Tools for AI assistants | [Docs](https://py.sdk.modelcontextprotocol.io/) | 2.4.0 |
| Pydantic Settings | Configuration | [Docs](https://docs.pydantic.dev/) | 2.16.4 |
| DailyMed web services | Source of drug labels | [Docs](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm) | v2 |
| RxNorm API | Medication name matching | [Docs](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html) | |
| openFDA drug label API | Planned supplementary source | [Docs](https://open.fda.gov/apis/drug/label/) | |

Limits, licensing and the date each was checked are in
[official references](docs/official-references.md).
