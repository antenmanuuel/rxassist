# 8. Check every quote in code before showing an answer

Date: 2026-12-21. Status: accepted. Review the model choice with the larger question set in
Phase 13.

## Context

A language model can write a convincing sentence with a source that does not say it. The
Claude API has its own citations feature, but it cannot be combined with structured output,
and we need both.

## Decision

- Claude gets the question and the eight best passages, and returns structured output: a
  decision (answer, not in the labels, or personal advice) and short statements. Each
  statement has quotes with the number of their source.
- Our code looks up every quote in its passage. Only spacing, quotation marks and dashes may
  differ. Numbers in a statement must also be in the passages that it cites.
- One bad citation removes the whole statement, and the page says how many were removed. If
  none is left, no answer is shown.
- Nothing is shown while Claude writes. The page streams progress, then the checked answer.
- An answer is written only when the reader asks for one. The passages are always shown, so
  the page is still useful without Claude.
- Before each call, its highest possible cost is reserved in the database. A call that could
  pass the monthly limit is never sent. Questions and answers are not stored.
- The default model is Claude Sonnet 5.6 at low effort. It was Opus 5.6 until 2026-12-21, when
  the user chose Sonnet: the same measured quality at half the price.

## Consequences

- A real quote does not prove that the sentence around it is right. The page says so. In our
  tests a second model found no unsupported statement, but judged 14 of 455 only partly
  supported.
- Correct statements are sometimes lost, for example when Claude writes "30 minutes" and the
  label says "half an hour". We prefer that to showing a number that is not in the label.
- A call that is stopped, or whose connection breaks, keeps its highest cost, about $0.20 with
  Opus. The total can only be too high, never too low.
- The limit protects the whole app, not each visitor. Limits for each
  visitor come in Phase 12 ([decision 17](0017-no-accounts-and-no-question-history.md)), and must exist before any deployment.

## Alternatives

- **The API's citations:** quotes are guaranteed to be real, but the output has no fixed
  structure for the decision and the statements.
- **Showing text while it is written:** feels faster, but shows sentences that may be removed.
- **Trying another model after a refusal by a safety check:** the API can do this by itself. We
  show the passages instead, so that the model and the cost are always known.
- **Prompt caching:** only our instructions repeat between questions, and they are too short
  a part of each request to matter.
- **Sonnet 5.6:** half the price, with a difference in quality too small to measure here.
- **Haiku 5.5:** about 45 times cheaper and twice as fast, with shorter answers and more
  statements that are only partly supported.
