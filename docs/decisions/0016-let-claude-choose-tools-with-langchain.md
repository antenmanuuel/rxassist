# 16. Let Claude choose tools, with LangChain

Date: 2026-12-22. Status: accepted. The user asked for LangChain; Claude chose where to use it.

## Context

In the answer workflow ([decision 13](0013-answer-through-a-bounded-workflow.md)) our code chooses
every step. It cannot answer "compare Advil and Tylenol, and where can I buy them near 60603?",
because nobody wrote that path. The MCP tools could, but no assistant had ever used them in a test.

## Decision

- A second, separate assistant at `/assistant`. The workflow stays the default for label questions
- LangChain's `create_agent` runs the loop: Claude asks for tools, our MCP server runs them, and
  Claude reads the results. It gets 8 of the 11 tools
- Plain code stays in charge before and after the loop:
  - Emergency, crisis and "ask first" rules run before any call, and again on symptom tool calls
  - Each statement needs a quote that our code finds in text that a tool returned in this run
  - Stores, version dates and danger signs are copied from the results, never written by Claude
- Limits: 6 Claude calls, 8 tool calls, 2 minutes. The last call has to answer
- A LangChain middleware reserves the highest cost in our ledger before each call
- LangChain's tracing service, LangSmith, is switched off in code

## Consequences

- Questions with several parts work without new code for each combination
- An answer costs about three times as much as with the workflow ($0.035 against $0.011) and takes
  about twice as long, on different questions
- The steps can differ between two runs of the same question
- Two answer paths have to be kept safe. They share the rules, the quote check and the ledger

## Alternatives

- **Replace the workflow:** more expensive and less predictable for simple questions.
- **`langchain-mcp-adapters`:** version 0.3.2 needs MCP below version 2, and we use 2.4. Our own
  bridge is about 40 lines. Review this when the adapter supports MCP 2.
- **LangChain for search or for the existing Claude calls:** ours are measured, and nothing is missing.
- **Our own loop with the Anthropic SDK:** possible, and one dependency fewer. LangChain adds tested
  limits, middleware and structured answers, and the user wants to learn it.
