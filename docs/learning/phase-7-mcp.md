# Phase 7: MCP server

## What it is

MCP (Model Context Protocol) is a shared language between AI assistants and tools. Before it,
every assistant needed its own connection to every tool. It is often compared to USB: one plug
that fits many devices.

## What happens when an assistant uses it

1. The assistant starts `rxassist-mcp` and asks which tools exist. It gets names, descriptions
   and input types.
2. Someone asks about metformin and alcohol. The assistant's model reads the descriptions and
   picks `search_drug_documentation`.
3. `Guard` checks the rate limit and starts the clock. The same `Searcher` as in the web app finds
   the passages.
4. The assistant may read the whole section, then check its quote with `verify_citation`.
5. The assistant writes the answer.

| File in `rxassist_mcp/` | Job |
|---|---|
| `server.py` | Puts everything together and starts it |
| `tools.py` | What each tool is called, accepts and says about itself |
| `labels.py`, `results.py` | Read labels and give them a fixed shape |
| `guard.py` | Time limit, rate limit and clear errors |
| `resources.py`, `prompts.py` | Documents to attach and tasks to start |
| `http.py` | Access with a token |

## Ideas worth knowing

**Three kinds of things.** The model chooses tools, the application or person attaches resources,
and a person starts prompts.

**A description is an instruction for a model.** It is the only thing the model knows when it
chooses. Ours also say what a tool does not do.

**STDIO.** The two programs talk through standard input and output, like a phone line. One stray
`print` would break it, so logs go to standard error.

**Two locks.** Our code has no tool that writes, and the database refuses writes too. If one
fails, the other holds. This is called defense in depth.

**Thin entry points.** The API and the MCP server are two doors to the same room. A fix in the
search reaches both.

## When something fails

| What happens | What the assistant gets |
|---|---|
| Unknown label | A message that names the tool to use next |
| Wrong argument | Which one, and why |
| Database down | "Not available", without details |
| OpenSearch down | Results by meaning, with `complete` set to false |
| Too slow, or too many calls | A message to narrow the request or wait |

## Interview questions

**Why MCP and not just your REST API?** The API is for programs whose author read the
documentation. MCP describes itself, so an assistant can find and use the tools alone.

**How do you know both give the same evidence?** They call the same function, a test compares
them, and I compared them on the running system.

**Why not return the whole label?** It would fill the model's context and cost more, and models
find details less reliably in long text. A table of contents lets it choose.

**How do you stop an assistant from misquoting?** I can't fully. I give it a tool that checks. In
the web app my code controls every step, so there it is enforced. That is the main difference
between a workflow and an agent.

**Is it safe on the internet?** No. It listens on one computer. It would need HTTPS, accounts and
limits for each user.

**What did you leave out?** Safety communications, because there is no data for them. A tool that
always returns nothing would make the assistant think there are no warnings.
