# Phase 6: Claude integration

## What happens when someone asks for an answer

1. `Answerer` finds the eight best passages with the search from Phase 5.
2. `SpendingLedger.reserve` records the highest cost that the call can have. Over the limit, the
   call is not sent.
3. Claude gets the instructions, the passages and the question, and returns a decision,
   statements and quotes in a fixed structure.
4. The real cost replaces the reserved one.
5. `check` looks up every quote and number. Statements that fail are removed.
6. The API sends the checked answer. Until then it only sent the name of each step.

| File in `rxassist_core/generation/` | Job |
|---|---|
| `spending.py` | Prices, reservations and the monthly limit |
| `claude.py` | One request, its cost, and what can go wrong |
| `answers.py` | Instructions, checks and the order of steps |
| `evaluation.py` | Comparing models |

## Ideas worth knowing

**Grounding.** Claude may use only the passages we send. The instructions ask for this; the
checks enforce the part that code can check.

**Structured output.** The API makes the response follow a JSON schema, so we read fields and do
not search through text. The newest models can still fail to match it, so we handle that too.

**A real quote and a supported claim are different.** Code can prove that a quote exists. Whether
the sentence follows from it needs judgment. We test that with a second model and warn the
reader.

**Untrusted text.** A label or a question could contain "ignore your instructions". Both are put
inside marked blocks they cannot close, and Claude is told that they are data. The strongest
protection is that Claude has no tools here, and its output is checked.

**Reserve, then settle.** Checking the total after a call is too late, and two calls at the same
time could both see room for one. So a call books its highest cost first, under a database
lock. A hotel does the same with a card.

**Abstaining.** "The labels don't answer that" is a correct result. We measure it on questions
without an answer.

## When something fails

| What happens | What the reader sees |
|---|---|
| No key, Claude down, network lost | A message; the passages stay |
| Monthly limit reached | A message without a "Try again" button |
| Refusal by a safety check, incomplete output | A message; the call is still paid for |
| Some statements fail the check | The rest, and how many were left out |
| All statements fail | No answer |

## Interview questions

**How do you stop the model from inventing sources?** It cannot name a source freely. It gives a
number and a quote, and code must find that quote in that passage. Otherwise the statement is
removed.

**So are the answers always right?** No. The quote is real, but the sentence can leave out a
condition. A second model judged 188 of 191 statements fully supported with Opus. That judge
is also Claude, so a person still has to review a sample.

**Why not stream the text?** We would show sentences and then take some away. For medication
information, waiting about four seconds is better.

**Why not use the API's own citations?** They cannot be combined with structured output. We
wanted the decision and the statements as fields, and looking up a quote is a few lines of code.

**How did you choose the model?** Three models, the same passages and 70 questions. All declined
everything they should. Opus and Sonnet were equally good within our margin, and Haiku was
about 45 times cheaper than Opus but less exact. We start with Opus; moving to Sonnet is one
setting.

**How do you control cost?** Answers are written only on request, output is capped, and a
reservation makes the monthly limit hard. The test starts six calls at once with room for two,
and exactly two are sent.

**What went wrong?** An evaluation hit the limit and lost results that were already paid for. The
limit was right and the evaluator was not: one failed call must not throw away the others.
