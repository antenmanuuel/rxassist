# Official references

Only technology in use, or an external API already checked, is listed here. Each
new dependency is added when a feature needs it.

## Data sources

Checked on 2026-12-21 with single live requests.

### DailyMed web services v2 (primary source)

- Docs: https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm
- Base URL: `https://dailymed.nlm.nih.gov/dailymed/services/v2`
- No API key. GET only.
- `/spls.json?drug_name=...&pagesize=...&page=...` lists labels. The metadata has
  `total_elements`, `total_pages` and `next_page_url`.
- `/spls/{SETID}/history.json` lists versions. Version numbers can have gaps.
- `/spls/{SETID}.xml` returns the current label. The `.json` form returns 415, so
  label content must be parsed from XML.
- `/getFile.cfm?type=zip&setid=...&version=...` (outside the v2 base URL) downloads
  a specific version. Confirmed for a non-current version.
- Label XML is HL7 v3 (`urn:hl7-org:v3`). Sections carry LOINC codes, for example
  `34070-3` for contraindications.
- Missing values can be the string `"null"` rather than JSON null.
- The current label and the same version from `getFile.cfm` were byte for byte the same
  for the two labels compared.
- Unverified: no rate limit was found on the web services page. We send at most 2
  requests per second.

### RxNorm API

- Docs: https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html
- Terms: https://lhncbc.nlm.nih.gov/RxNav/TermsofService.html
- `https://rxnav.nlm.nih.gov/REST/rxcui.json?name=metformin` returns RxCUI 6809.
- `/rxcui.json?idtype=UNII_CODE&id=...` finds a concept by FDA substance code, and
  `/rxcui/{id}/related.json?tty=IN` gives its general ingredient.
- `/rxcui.json?name=...&search=2` also finds brand names, and `idtype=NDC` finds packages.
- No API key needed. Limit: 20 requests per second per IP address. We send at most 10.

### openFDA drug label API (supplementary)

- Docs: https://open.fda.gov/apis/drug/label/
- Limits: https://open.fda.gov/apis/authentication/
- Without a key: 240 requests per minute and 1,000 per day per IP address. With a
  free key: 240 per minute and 120,000 per day.
- License: CC0 public domain unless noted (https://open.fda.gov/license/).
- openFDA describes its results as unvalidated and not for medical decisions.

## Python API service

Exact versions are locked in `uv.lock`.

| Package | Version | Purpose | Documentation | Source |
|---|---|---|---|---|
| Python | 3.13 | Runtime, pinned in `.python-version` | https://docs.python.org/3.13/ | https://github.com/python/cpython |
| FastAPI | 0.168.4 | HTTP routing, validation, OpenAPI | https://fastapi.tiangolo.com/ | https://github.com/fastapi/fastapi |
| Pydantic Settings | 2.16.4 | Typed configuration from environment variables | https://docs.pydantic.dev/ | https://github.com/pydantic/pydantic-settings |
| Uvicorn | 0.58.0 | ASGI server | https://www.uvicorn.org/ | https://github.com/encode/uvicorn |
| uv | 0.11.32 | Dependencies, lockfile and workspace | https://docs.astral.sh/uv/ | https://github.com/astral-sh/uv |
| SQLAlchemy | 2.1.10 | Async database access and connection pool | https://docs.sqlalchemy.org/ | https://github.com/sqlalchemy/sqlalchemy |
| asyncpg | 0.32.0 | PostgreSQL driver | https://magicstack.github.io/asyncpg/ | https://github.com/MagicStack/asyncpg |
| Alembic | 1.20.1 | Database migrations | https://alembic.sqlalchemy.org/ | https://github.com/sqlalchemy/alembic |
| HTTPX | 0.29.0 | Async requests to public data sources | https://www.python-httpx.org/ | https://github.com/encode/httpx |
| defusedxml | 0.7.1 | Safe parsing of downloaded XML | https://pypi.org/project/defusedxml/ | https://github.com/tiran/defusedxml |
| Testcontainers | 4.15.0 | Throwaway PostgreSQL for tests | https://testcontainers-python.readthedocs.io/ | https://github.com/testcontainers/testcontainers-python |
| pytest | 9.2.0 | Tests | https://docs.pytest.org/ | https://github.com/pytest-dev/pytest |
| MCP Python SDK | 2.4.0 | MCP server and test client | https://py.sdk.modelcontextprotocol.io/ | https://github.com/modelcontextprotocol/python-sdk |
| Anthropic SDK | 2.23.0 | Claude API client | https://platform.claude.com/docs/ | https://github.com/anthropics/anthropic-sdk-python |
| nginx | 1.30.9 | Shares requests among API copies, optional | https://nginx.org/en/docs/ | https://github.com/nginx/nginx |
| redis-py | 8.2.1 | Cache client, MIT license | https://redis.readthedocs.io/ | https://github.com/redis/redis-py |
| LangGraph | 1.3.5 | The fixed steps of a written answer | https://docs.langchain.com/oss/python/langgraph/overview | https://github.com/langchain-ai/langgraph |
| LangChain | 1.7.1 | The assistant that chooses its own tools | https://docs.langchain.com/oss/python/langchain/overview | https://github.com/langchain-ai/langchain |
| langchain-anthropic | 1.9.3 | Claude for LangChain | https://pypi.org/project/langchain-anthropic/ | https://github.com/langchain-ai/langchain |
| httpx2 | 2.18.1 | Used by the Anthropic SDK and the FastAPI test client | https://pypi.org/project/httpx2/ | |
| Ruff | 0.17.8 | Linting and formatting | https://docs.astral.sh/ruff/ | https://github.com/astral-sh/ruff |
| mypy | 2.5.0 | Static type checking | https://mypy.readthedocs.io/ | https://github.com/python/mypy |

Notes, checked on 2026-12-21:

- Python 3.13 rather than 3.15: PyTorch 2.16.0, asyncpg 0.32.0 and
  confluent-kafka 2.16.2, which later phases need, publish 3.13 wheels. 3.15
  support was not checked.
- Starlette, which FastAPI is built on, now lists `httpx2` as the dependency for
  its test client. Older examples use `httpx`.
- Checked on 2026-12-22: LangChain and LangGraph are MIT licensed and need no account. We do not use
  LangSmith, their online tracing service. `langchain-mcp-adapters` 0.3.2 does not support MCP 2.
- `/health` shows the environment name. Review that before any public deployment.

## Database

| Technology | Version | Purpose | Documentation |
|---|---|---|---|
| PostgreSQL | 18 | Source of truth | https://www.postgresql.org/docs/18/ |
| pgvector | 1.0.0 | Vector similarity search | https://github.com/pgvector/pgvector |

Image: `pgvector/pgvector:1.0.0-pg18`. PostgreSQL 18 images store data below
`/var/lib/postgresql`, not `/var/lib/postgresql/data` as older guides show.

## Search

| Technology | Version | Purpose | Documentation |
|---|---|---|---|
| OpenSearch | 3.10.1 | BM25 word search | https://docs.opensearch.org/ |
| opensearch-py | 3.2.0 | OpenSearch client | https://github.com/opensearch-project/opensearch-py |
| Sentence Transformers | 6.3.0 | Runs both models | https://www.sbert.net/ |
| PyTorch | 2.16.0 | Used by Sentence Transformers | https://docs.pytorch.org/docs/stable/ |
| pgvector for Python | 0.5.1 | Vector columns in SQLAlchemy | https://github.com/pgvector/pgvector-python |
| BGE small English v1.5 | revision `5c38ec7c` | Embedding model, 384 numbers, MIT license | https://huggingface.co/BAAI/bge-small-en-v1.5 |
| MiniLM L6 v2 cross-encoder | revision `233902d2` | Reranking, Apache 2.0 license | https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2 |

- The model reads at most 512 tokens. The longest passage with its headings has 304.
- Its authors recommend a fixed instruction before short questions, and none before
  passages.
- `DISABLE_SECURITY_PLUGIN` turns off passwords and encryption in OpenSearch. It is only
  acceptable for the local setup.
- `ts_rank` is described at https://www.postgresql.org/docs/18/textsearch-controls.html

## Frontend

Exact versions are locked in `frontend/pnpm-lock.yaml`.

| Package | Version | Purpose | Documentation |
|---|---|---|---|
| Next.js | 16.5.3 | Web framework, App Router | https://nextjs.org/docs |
| React | 19.3.1 | User interface | https://react.dev/ |
| TypeScript | 5.9.3 | Static types | https://www.typescriptlang.org/docs/ |
| Tailwind CSS | 4.3.3 | Styling | https://tailwindcss.com/docs |
| openapi-typescript | 7.13.0 | Types generated from the API | https://openapi-ts.dev/ |
| openapi-fetch | 0.17.0 | Small typed HTTP client | https://openapi-ts.dev/openapi-fetch/ |
| Vitest | 5.1.2 | Tests | https://vitest.dev/ |
| Testing Library (React) | 16.3.3 | Component tests | https://testing-library.com/ |

- TypeScript is held at 5.9.3. See decision record 4.
- Next.js also ships its documentation in `node_modules/next/dist/docs/`.
- The Hanken Grotesk and Source Serif 4 fonts are downloaded at build time, so a build needs internet access.

## Claude API

Checked 2026-12-21.

| Model | Input, per million tokens | Output, per million tokens |
|---|---|---|
| `claude-opus-5-6` | $4 | $20 |
| `claude-sonnet-5-6` | $2 | $10 |
| `claude-haiku-5-5`, prompts up to 100,000 tokens | $0.10 | $0.50 |

- [Prices](https://platform.claude.com/docs/en/about-claude/pricing). They are also in
  `generation/spending.py`; update both together.
- [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
  cannot be combined with the API's citations.
- Models after version 5.5 can stop without matching the schema. The call is still billed. See
  [later models](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models).
- Thinking is always on for Opus 5.6 and counts as output. Effort controls how much.

## Model Context Protocol

Checked 2026-12-21.

- Version 2 of the Python SDK renamed `FastMCP` to `MCPServer`. See the
  [migration guide](https://py.sdk.modelcontextprotocol.io/v2/migration/).
- SDK and client agreed on protocol version 2026-07-28.
- At the INFO level the SDK logs error messages of tools, so the server logs warnings only.
- Setup for [Claude Code](https://code.claude.com/docs/en/mcp) and
  [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

### All the Places (store locations)

- Site: https://www.alltheplaces.xyz
- Files: `https://data.alltheplaces.xyz/runs/latest/output/{cvs_us,walgreens,walmart_us}.geojson`
- License: CC0. Purpose: closest stores. Collected from the chains' own websites, so it can be
  out of date
