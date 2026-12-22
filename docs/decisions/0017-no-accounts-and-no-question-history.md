# 17. No accounts and no question history

Date: 2026-12-22. Status: accepted. Decided by the user.

## Context

Phase 12 planned sign-in with limits for each user. Phase 9 added `/history`, an optional list of
questions kept in the browser.

## Decision

- No accounts, sign-in or user profiles
- `/history` and the saved answers are removed. RxAssist keeps no list of anyone's questions
- Phase 12 becomes "Security and privacy": limits for each visitor instead of each user, tests that
  questions, symptoms and locations are never stored or logged, and a review of the MCP token

## Consequences

- There are no passwords or personal data to protect, and nothing to share between users by mistake
- A written answer is gone when the page is closed, and asking again costs money again. The Redis
  cache can help here, without linking a question to a person
- Limits by network address are weaker than limits by user: people behind one network share them
- The project does not show authentication or roles. Do not claim them in a resume
