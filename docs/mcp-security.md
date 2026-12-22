# MCP security

| Risk | Protection |
|---|---|
| An assistant changes data | No tool writes, and PostgreSQL refuses every change on these connections |
| An assistant reaches files, commands or other addresses | No tool offers it. Only RxNorm is called, at a fixed address |
| Strange input | Every argument has a type, a length and a range |
| An assistant that loops | 60 calls a minute and 30 seconds for each |
| Very long results | About 20,000 characters of label text |
| Health information in logs | Logs name the kind of problem, never the question. Tested |
| Error messages with internal details | Unexpected errors reach the assistant without their text |
| Another program uses the HTTP server | A token of at least 32 characters, compared in constant time |
| A website uses the HTTP server through the browser | Other host names and origins are refused |
| Visitors use the tools on the connect page | The API runs them on read-only connections, without RxNorm, with one shared limit of 60 calls a minute ([decision 15](decisions/0015-try-tools-through-the-api.md)) |

## What remains

- **Text in a label could contain instructions.** The server tells assistants that label text is
  data, but the assistant decides. Reading is all that these tools allow, but the assistant may
  have other tools that can do more.
- **Questions go to the assistant's provider**, and `resolve_medication` sends the name to
  RxNorm. A symptom and a ZIP code reach the provider too. The connect page tells people to leave
  out personal health details.
- **`verify_citation` proves that a quote exists**, not that a claim follows from it. The
  assistant can also skip it. In the web app, our own code makes that check every time.
- **An assistant can ignore the guidance** for an emergency or name a dose from a label. On the
  website, our own code handles both.
- **STDIO has no password.** The assistant starts the server as the same user of the computer.
- **One token is not user accounts.** HTTP listens on this computer only. Before anyone else uses
  it, it needs HTTPS and sign-in (Phase 12).
