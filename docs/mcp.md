# MCP server

Eleven read-only tools, so that assistants such as Claude can search the same labels as the web app.
The app shows live examples at `/connect`.

## Connect

Load the labels first (see the [README](../README.md#run-it-locally)), and keep the database running. No
Claude API key is needed, because the assistant writes the answer itself.

**Claude Code:**

```bash
claude mcp add --scope user rxassist -- uv run --directory /path/to/rxassist rxassist-mcp
claude mcp get rxassist    # should say "Connected"
```

**Claude Desktop:** open Settings, Developer, Edit Config, and add the entry from
[.mcp.json.example](../.mcp.json.example). These steps come from the official guide and were not tested.

**Over HTTP**, for a program on the same computer:

```bash
export RXASSIST_MCP_TOKEN=$(openssl rand -hex 32)
uv run rxassist-mcp --http    # http://127.0.0.1:8002/mcp, with the token as a Bearer header
```

## Tools

| Tool | Returns |
|---|---|
| `search_drug_documentation` | Closest passages for a question |
| `search_medications` | Stored medications and the IDs of their labels |
| `resolve_medication` | Active ingredients of a name, NDC or RxCUI, from RxNorm |
| `get_drug_label` | Products, source and table of contents |
| `get_label_section` | Exact text of a section |
| `compare_drug_labels` | The same part of 2 to 4 labels |
| `get_label_history` | Stored versions, newest first |
| `find_otc_options` | Products for a symptom, with warnings and danger signs |
| `find_nearby_stores` | Closest CVS, Walgreens and Walmart to a ZIP code |
| `verify_citation` | Whether a quote is really in a label, and where |
| `get_source_metadata` | Address, manufacturer, dates and checksum of a label |

Every result names its label and version, as readable text and as structured data. There are also five
resources and six prompts.

## Security

| Risk | Protection |
|---|---|
| An assistant changes data | No tool writes, and PostgreSQL refuses changes on these connections |
| It reaches files, commands or other addresses | No tool offers it. Only RxNorm is called, at a fixed address |
| Loops or very long results | 60 calls a minute, 30 seconds each, about 20,000 characters |
| Health information in logs | Logs name the kind of problem, never the question |
| Another program or a website uses the HTTP server | A token, and other host names and origins are refused |

**What remains:** label text could contain instructions, and the assistant decides whether to follow them.
Questions go to the assistant's provider. `verify_citation` proves that a quote exists, not that a claim
follows from it, and an assistant can skip it. The web app checks every quote itself.
