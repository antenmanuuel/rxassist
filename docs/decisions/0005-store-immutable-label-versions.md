# 5. Store each label version once and never change it

Date: 2026-12-21. Status: accepted.

## Context

Manufacturers revise labels. An answer that cites a label must still be checkable
after the label changes, and two versions must be comparable. Loading can also be
repeated, run twice at once, or fail halfway.

## Decision

- A `labels` row stands for one DailyMed set ID. Each published version is its own
  `label_versions` row with its own products and sections.
- Each version keeps the original XML and its SHA-256 hash.
- Loading a version that is already stored changes nothing. If the content differs
  under the same version number, the load fails and is recorded for a person to look at.
- The current version is the highest stored version number. It is worked out when
  reading, not saved as a flag.
- A version is saved in one transaction, after all network requests are finished.
  A row lock on the label makes parallel loads of it take turns.
- Medications come from RxNorm, found by the FDA substance code in the label and not
  by name. Labels say "lisinopril anhydrous"; RxNorm maps that code to "lisinopril".

## Consequences

- A citation can name a version and always lead to the same text.
- Versions can be loaded in any order, and a repeated load is safe. Kafka will need
  this in Phase 10, because it can deliver the same event twice.
- Storage grows with each version. The original XML is 69 to 363 KB for
  each version stored so far.
- The rule is kept by the application code. The database does not block an `UPDATE`.
- A parser fix does not reach stored versions by itself. The kept XML makes parsing
  them again possible, but that command does not exist yet.

## Alternatives

- **Overwrite with the newest version:** simpler, but old citations would break.
- **An `is_current` flag:** quicker to read, but it can disagree with the versions.
- **Keep only the parsed text:** smaller, but parser mistakes could not be found or fixed.
