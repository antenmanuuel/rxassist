# 10. Add over-the-counter labels

Date: 2026-12-21. Status: accepted.

## Context

People buy many medicines without insurance: over-the-counter products, store brands and
low-cost generics. DailyMed has these labels too, but they are written differently. They follow
the "Drug Facts" format, with other section codes, and people search for them by brand.

## Decision

- Each label version stores its category, prescription or over the counter, taken from the
  document type in the label. Other types, such as animal drugs, are refused.
- The common questions on a label page, and the topics in the MCP tools, know the Drug Facts
  codes. "Stop use and ask a doctor" is a new one.
- Brand names come from RxNorm. A question that names a brand is limited to that product's
  label if we have it, and otherwise to labels with the same single ingredient. Brands with
  several ingredients are left out: Percocet must not lead to plain acetaminophen. A list of
  seven brands in the code covers combinations and spellings that RxNorm lacks, such as NyQuil.
  They only lead to their own labels.
- An ingredient is named after the substance on the label, such as calcium carbonate. Its active
  part, "calcium ion", is only used when RxNorm does not know the substance.
- The list of labels is a file in the repository, chosen by hand from DailyMed searches.

## Consequences

- One ingredient can have several nearly identical labels, which compete in search results.
- The label says how a product is sold, not what it costs. DailyMed has no prices.
- Brand names and ingredients are refreshed when a label is loaded again. Its text never
  changes.

## Alternatives

- **Load every over-the-counter label:** there are many thousands, mostly copies of each other.
  They would slow down loading and fill the results, and nobody could check them.
- **A hand-written list of all brands:** simple, but it would go out of date and miss names.
- **Guess the category from the title or manufacturer:** the document already states it.
