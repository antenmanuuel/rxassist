# RxAssist

Search, compare and verify public medication documentation in plain language, with
answers that link back to the original drug label.

> **Educational project.** RxAssist retrieves public documentation. It does not give
> medical advice and is not clinically validated, FDA approved or HIPAA compliant.

![The assistant answers a question about Advil and Tylenol. A highlighted quote from the label is open under its first sentence, and the steps it chose are listed beside it.](docs/images/assistant.png)

<p>
  <a href="docs/videos/web-app.mp4"><img src="docs/videos/web-app.jpg" width="49%" alt="Play the video of the web app"></a>
  <a href="docs/videos/mcp-terminal.mp4"><img src="docs/videos/mcp-terminal.jpg" width="49%" alt="Play the video of Claude Code using the MCP server"></a>
</p>

## What it does

- **Search 137 drug labels in plain English**, by meaning and by exact words
- **Get written answers from Claude**, where code finds every quote in the label before you see it
- **Ask an assistant** that chooses its own steps, for questions with several parts
- **Get help with a symptom:** products, warnings and nearby stores. Emergencies get a number to call
- **Use it from Claude Code** through an MCP server with 11 read-only tools

| | |
|---|---|
| ![Search results with a passage from a metformin label and a link to its section](docs/images/search.png) | ![Replay of a real session with three MCP tool calls: a label search, nearby stores and a quote check](docs/images/mcp.png) |

## Results

| What | Result |
|---|---|
| Relevant sections in the first five results | 85%, against 66% with keyword search |
| Answers that cite an expected section | 52 of 52. It declined 6 other answerable questions |
| Right tools chosen by the assistant | 22 of 24 questions |
| P95 of repeated searches, 20 simulated people | 114 ms, against 1,958 ms without the cache |

The question sets are small, written by Claude and not yet reviewed by a person. Embeddings alone find as many
sections as the full pipeline. See the [methods and limits](docs/benchmark-results.md).

## How it works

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
    sources[DailyMed, RxNorm] --> loader[Load and index commands]
    loader --> pg
    loader --> search
```

RxAssist finds the source first, answers only from it, and checks each quote in code. Read more about the
[architecture](docs/architecture.md), the [main decisions](docs/decisions.md) and the [MCP server](docs/mcp.md).

## Run it locally

Requires [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and pnpm. Docker is optional.

### 1. Start the database

Choose one way. Both use port 5432, so do not run them together.

**With Docker:**

```bash
cp .env.example .env
docker compose up -d --wait
```

**Without Docker**, follow the steps for your system. PostgreSQL is enough to run the app.

<details>
<summary><b>Mac</b></summary>

With [Homebrew](https://brew.sh):

```bash
cp .env.example .env
brew install postgresql@18 pgvector
brew services run postgresql@18
PSQL="$(brew --prefix postgresql@18)/bin/psql"
"$PSQL" postgres -c "CREATE ROLE rxassist LOGIN PASSWORD 'local-development-only'"
"$PSQL" postgres -c "CREATE DATABASE rxassist OWNER rxassist"
"$PSQL" rxassist -c "CREATE EXTENSION vector"
```

If the first `psql` command cannot connect, wait a few seconds and try again.

Optional services:

```bash
brew install opensearch redis
brew services run opensearch
brew services run redis
```

To stop a service, run `brew services stop` with its name, such as `brew services stop postgresql@18`.

</details>

<details>
<summary><b>Linux</b> (Ubuntu or Debian)</summary>

Ubuntu does not include PostgreSQL 18, so the second command adds
[PostgreSQL's own package source](https://wiki.postgresql.org/wiki/Apt):

```bash
cp .env.example .env
sudo apt install -y postgresql-common ca-certificates
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y
sudo apt install -y postgresql-18 postgresql-18-pgvector
sudo service postgresql start
sudo -u postgres psql -c "CREATE ROLE rxassist LOGIN PASSWORD 'local-development-only'"
sudo -u postgres psql -c "CREATE DATABASE rxassist OWNER rxassist"
sudo -u postgres psql rxassist -c "CREATE EXTENSION vector"
```

Optional services. For OpenSearch, this downloads the small edition, about 250 MB. It has no password and
accepts connections from this computer only. On an ARM computer, replace `x64` with `arm64`.

```bash
sudo apt install -y redis-server
sudo service redis-server start

cd ~
curl -LO https://artifacts.opensearch.org/releases/core/opensearch/3.10.1/opensearch-min-3.10.1-linux-x64.tar.gz
tar xzf opensearch-min-3.10.1-linux-x64.tar.gz
OPENSEARCH_JAVA_OPTS="-Xms512m -Xmx512m" ./opensearch-3.10.1/bin/opensearch
```

OpenSearch keeps running in that terminal. Go on in a new one, back in the project folder. Press Ctrl+C to
stop it, and run `sudo service postgresql stop` to stop PostgreSQL.

</details>

<details>
<summary><b>Windows</b></summary>

Use [WSL](https://learn.microsoft.com/windows/wsl/install), which runs Ubuntu inside Windows. In PowerShell
as an administrator:

```powershell
wsl --install
```

Restart the computer and open Ubuntu from the Start menu. Then do everything there, and not in PowerShell:

1. Install uv, Node.js and pnpm in Ubuntu, even if Windows already has them
2. Clone this repository into your Ubuntu home folder
3. Follow the Linux steps above, then the steps below

Open the app in your normal Windows browser.

</details>

The password is the example one from `.env`. The optional services do this:

| Service | Without it |
|---|---|
| OpenSearch, about 1 GB of memory | Search works by meaning only, not by exact words |
| Redis | Repeated searches are slower |

If you add OpenSearch later, run `uv run rxassist-index` again.

The database and search steps were tested on a Mac and on Ubuntu 24.04. Windows was not tested.

### 2. Load the labels and start the API

```bash
uv sync --all-packages
uv run alembic -c packages/core/alembic.ini upgrade head
uv run rxassist-ingest packages/core/seed-labels.txt --previous 1
uv run rxassist-ingest packages/core/pharmacy-labels.txt
uv run rxassist-index
uv run rxassist-stores
uv run uvicorn rxassist_api.main:create_app --factory --reload
```

If `rxassist-stores` fails because its source is down, go on and run it again later. Only finding
nearby stores needs it.

### 3. Start the web app

In a second terminal:

```bash
cd frontend
pnpm install
pnpm dev
```

Open http://localhost:3000 for the app or http://localhost:8000/docs for the API docs.

With Docker, `docker compose down` stops the services. The labels stay stored.

The labels take a few minutes to load and prepare the first time. We send DailyMed at most two
requests per second. Every command is safe to run again.

Written answers and the assistant need a Claude API key in `.env`. An answer costs about 1 to 4 cents,
and calls stop at a monthly limit of $5 unless you change it. Everything else works without a key. All
settings are in [.env.example](.env.example).

## Checks

```bash
uv run ruff check . && uv run mypy
uv run pytest                        # needs Docker
uv run pytest -m "not integration"   # quick, no Docker
cd frontend && pnpm lint && pnpm typecheck && pnpm test
```

## Data

Drug labels from [DailyMed](https://dailymed.nlm.nih.gov/), medication names from
[RxNorm](https://lhncbc.nlm.nih.gov/RxNav/), and store locations from
[All the Places](https://www.alltheplaces.xyz) (CC0).
