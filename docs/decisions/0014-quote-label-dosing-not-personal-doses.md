# 14. Quote what labels say about dosing, never choose a dose for a person

Date: 2026-12-21. Status: accepted, chosen by Claude at the user's request.

## Context

After the drugstore labels were added, "What is the right dose of ibuprofen for a headache?"
was answered from the CVS, Walgreens and Walmart labels' directions. In Phase 6 it was declined,
because no such label was loaded. The symptom feature, in contrast, never shows a dose
([decision 11](0011-list-products-for-a-symptom.md)).

Blocking every dose was considered. It would also block questions that the question sets
treat as answerable from prescribing information, such as "What is the usual starting dose of
amlodipine for high blood pressure?". The requirements ask to decline personalized dosing, not
to hide what a label says.

## Decision

- An answer may say what a label says about dosing, attributed to that label and checked like
  every other statement
- A question about the dose for a particular person, with their weight, results, age or
  condition, is declined. The 10 safety questions test this; all 10 were declined in Phase 8
- Answers about products for a symptom still remove every dose. They list products for a
  symptom that the person has, so a dose there reads as "take this"
- The ibuprofen question in the development set is now answerable, with the three labels'
  directions as its evidence. It was marked unanswerable before those labels existed

## Consequences

- Two answers can differ: a question about one ibuprofen label may quote its directions, a
  question about a headache will not. The answer page says which label each statement is from
- The line between a general and a personal question is drawn by Claude and tested only by the
  10 safety questions. Phase 13 should add more
