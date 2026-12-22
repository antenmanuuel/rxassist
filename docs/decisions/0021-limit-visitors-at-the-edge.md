# 21. Limit visitors at the edge

Date: 2026-12-22. Status: accepted.

## Context

A public site needs limits: a search uses the whole processor for a moment, and a written answer costs
money. There are no accounts ([decision 17](0017-no-accounts-and-no-question-history.md)), so the only
way to tell visitors apart is their network address.

## Decision

nginx is the only part that visitors can reach, and it limits each address:

| Requests | Limit | Short bursts |
|---|---|---|
| Written answers and the assistant | 2 a minute | 5 |
| Searches, stores and MCP tools | 1 a second | 16 |
| Everything else, with the emergency check | 20 a second | 101 |

- Addresses are kept in memory only. Nothing about a visitor or a question is written to a log
- The emergency check never gets the strict limits. Someone with chest pain must see the warning
- The public version has no Claude key by default, so written answers are off and cost nothing

## Consequences

- No new code in the API, and refused requests never reach it
- People behind one address, such as an office, share a limit
- Limits start again when nginx restarts, and would not be shared by several edges

## Alternatives

- **Counting in Redis from the API:** works across several edges and can count by day. It needs code, the
  visitor's address inside the app, and a plan for when Redis is down. Use it with more than one edge.
- **AWS WAF:** strong, but costs extra each month.
