# Phase 4: Baseline retrieval

## What happens

**Preparing (once per label version, `rxassist-index`)**

1. `retrieval/chunking.py` splits each section into passages.
2. `retrieval/indexing.py` adds the medication name and headings to each passage.
3. `retrieval/embedding.py` turns each passage into 384 numbers that describe its meaning.
4. PostgreSQL stores the passage, its numbers and its word list in `chunks`.

**Searching**

1. The browser sends the question to a Next.js route, which calls `POST /api/v1/search`.
2. `retrieval/search.py` compares it with the stored passages, by words or by meaning.
3. The best passage of each section comes back with its label, version and position.
4. The link opens that version of the label at that section.

**Measuring (`rxassist-evaluate`)** runs both searches on questions with known answers.

## Ideas worth knowing

**Embedding.** A list of numbers for a text. Texts with similar meaning get similar
numbers, so "cold turkey" can find "abrupt discontinuation".

**Cosine similarity.** Compares the direction of two lists of numbers. Closer to 1 means
more alike. It is not the chance that an answer is right.

**Full-text search.** PostgreSQL reduces words to their stem, so "crushed" matches
"crush". It drops common words and matches the rest. We accept any matching word,
because questions rarely share every word with the answer.

**Passage size is a tradeoff.** Large passages mix topics and blur their meaning. Small
ones lose the context that explains them.

**Development and held-out sets.** Settings chosen by looking at questions fit those
questions. An honest final score needs questions that were never used for a choice.

**Exact and approximate search.** An exact search compares every passage and never misses
one. An approximate index is faster on large collections but can miss the best result.

## Interview questions

**Why write the questions before looking at results?** Otherwise it is easy to pick
questions and "correct" sections that favor what the search already finds.

**Search by meaning won. Why keep word search?** It ranked the right section higher on
some questions, still works when the model is unavailable, and handles exact names and
numbers predictably. Phase 5 tests whether combining them beats either one.

**Why measure sections and not passages?** Changing the passage size changes every
passage. Sections stay the same, so results remain comparable.

**Is a hit rate of 100% good?** It is 26 questions that we wrote ourselves. It is a
starting point for comparison and does not prove quality.

**What happens to a question the labels cannot answer?** Search still returns the closest
passages. The page warns the reader. Refusing to answer needs a separate check.

**What if the model changes?** The new name no longer matches the one stored with each
passage. Search reports that the index is missing until `rxassist-index` has rebuilt it.

**How do you keep health questions private?** They are sent in the request body and not
in the address, which servers usually log. Database errors leave out the query values. The
model runs locally.
