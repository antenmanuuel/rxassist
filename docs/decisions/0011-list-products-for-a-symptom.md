# 11. List products for a symptom with fixed rules

Date: 2026-12-21. Status: accepted.

## Context

People ask "I have a headache, suggest me medicine", and want to know where to buy it. The app
must not diagnose, recommend a treatment for one person or give a dose.

## Decision

- Fixed rules find the symptom. A product is listed only if the "Uses" section of its own
  over-the-counter label names that symptom. Claude does not choose them, so the list is free and
  the same every time.
- On request, Claude explains the warnings of the listed products from their label text, with one
  entry for each. Code adds the product name from the cited label, and marks the answer as partial
  if a product is missing. It is
  told not to recommend one, does not receive the directions section, and gets limited text.
  Emergencies and questions about a child or a pregnancy never reach it.
- Products are in alphabetical order, simpler ones first, with the label's own warnings and a
  notice to talk to a doctor or pharmacist first. None is recommended over another.
- Signs of an emergency show how to get help and nothing else. Questions about a child, a
  pregnancy or some health conditions lead to a pharmacist, without a list.
- Links lead to each store's own search for stock, and to a map app for the nearest store. A
  prescription medicine explains that it needs a prescription.
- The reader's location is covered by [decision 12](0012-find-stores-in-our-own-copy.md).

- Signs of something serious in "Do not use" and "Ask a doctor before use", such as chest pain, are
  copied from the labels by code and shown first. A summary cannot leave them out.
- Code removes any sentence from Claude that names an amount or how often to take something.
- Assistants get the same list through the MCP tool `find_otc_options`.

## Consequences

- General warnings are spread over several label sections, some without a code of their own. We
  recognize those by headings such as "Allergy alert", so an unusual heading can be missed.
- We cannot say "in stock" ourselves. We found no public stock service from CVS or Walmart, and
  a guess would send people to the wrong place.
- The rules know 26 symptoms in English. Unknown words fall back to the usual search.
- The list of emergency signs is short and was not reviewed by a clinician. It can miss some.

## Alternatives

- **Let Claude suggest a product:** flexible, but it can choose badly, costs money, and would be
  personal treatment advice.
- **The Walgreens developer program:** it describes services for stores and stock. It needs a key
  and an approved use, and its site was not reachable to read the terms. It would cover one store.
- **Stores from OpenStreetMap:** see decision 12.
