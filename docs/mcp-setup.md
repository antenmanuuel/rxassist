# Connect an AI assistant

The web app shows these steps at `/connect`, with commands for your own folder.

The assistant runs on the same computer as RxAssist. Load and index the labels first (see the
[README](../README.md#run-it-locally)), and keep the database and search running:

```bash
docker compose up -d --wait
```

No Claude API key is needed. The assistant writes the answer itself.

## Claude Code

```bash
claude mcp add --scope user rxassist -- uv run --directory /path/to/rxassist rxassist-mcp
claude mcp get rxassist
```

The second command should say "Connected". `--scope user` makes RxAssist available in every
folder. To remove it, run `claude mcp remove rxassist -s user`.

For one project only, copy [.mcp.json.example](../.mcp.json.example) to `.mcp.json` in that
project and set the path.

## Claude Desktop

Open Settings, then Developer, then Edit Config. Add the `rxassist` entry from
[.mcp.json.example](../.mcp.json.example) to `mcpServers`, quit Claude Desktop and open it again.
If it cannot find `uv`, use the full path that `which uv` prints.

## Over HTTP

For a program on the same computer that cannot start the server itself:

```bash
export RXASSIST_MCP_TOKEN=$(openssl rand -hex 32)
uv run rxassist-mcp --http
claude mcp add --transport http rxassist http://127.0.0.1:8002/mcp \
  --header "Authorization: Bearer $RXASSIST_MCP_TOKEN"
```

It accepts connections from this computer only. See [security](mcp-security.md).

## Check it without an assistant

```bash
npx @modelcontextprotocol/inspector uv run --directory /path/to/rxassist rxassist-mcp
```

## What was tested

On 2026-12-21, with real labels:

| Client | Result |
|---|---|
| MCP Python SDK 2.4.0, STDIO | All nine tools answered |
| MCP Python SDK 2.4.0, HTTP | Search answered; no token gives 401 |
| MCP Inspector 2.20.0, command line | Listed tools and prompts, called a tool |
| Claude Code 2.1.354, STDIO and HTTP | Connected. No conversation was tested |
| Claude Desktop | Not tested. The steps come from the official guide |

## Problems

| What you see | What to do |
|---|---|
| "The label database is not available" | Start it with `docker compose up -d --wait` |
| "Run rxassist-index" | Prepare the labels as in the README |
| The first search is slow | The models are still loading. Later searches are faster |
| "Too many calls" | The limit is 60 calls in a minute |
