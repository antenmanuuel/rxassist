# RxAssist

Search, compare and verify public medication documentation in plain language, with
answers that link back to the original drug label.

> **Educational project.** RxAssist retrieves public documentation. It does not give
> medical advice and is not clinically validated, FDA approved or HIPAA compliant.

## Status

In early development. Working today: loading real drug labels from DailyMed with their
version history, finding a medication by name, reading any stored label version, and
searching inside labels with a plain question. AI answers and the MCP server are
planned, not built. See the [roadmap](ROADMAP.md) and
[current progress](docs/current-progress.md).

Search combines BM25 and embeddings and reorders the results with a cross-encoder. On 53
answerable test questions it had a correct section in its first five results for 51.
Search by meaning alone also reached 51, but ordered the results slightly worse. The sets
are small and not yet reviewed by a person; see the
[method and limits](docs/benchmark-results.md).

## The problem

Drug labels are long, change over time, and differ by manufacturer and formulation.
Finding one fact, and proving which version of which label it came from, is slow. A
language model can answer quickly but may be wrong without showing it. RxAssist is
designed to retrieve the source first, answer only from it, and check each citation.

## Architecture

The web API and an MCP server for AI assistants will share the same retrieval and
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
uv sync
uv run alembic -c packages/core/alembic.ini upgrade head
uv run rxassist-ingest packages/core/seed-labels.txt --previous 1
uv run rxassist-index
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

`rxassist-ingest` downloads 11 example labels from DailyMed, each with its previous
version if there is one. `rxassist-index` prepares them for search, and downloads the
two search models the first time. Both are safe to run again.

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
| Pydantic Settings | Configuration | [Docs](https://docs.pydantic.dev/) | 2.16.4 |
| DailyMed web services | Source of drug labels | [Docs](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm) | v2 |
| RxNorm API | Medication name matching | [Docs](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html) | |
| openFDA drug label API | Planned supplementary source | [Docs](https://open.fda.gov/apis/drug/label/) | |

Limits, licensing and the date each was checked are in
[official references](docs/official-references.md).
