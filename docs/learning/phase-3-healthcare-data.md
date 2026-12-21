# Phase 3: Healthcare data

## What happens when a label is loaded

1. `cli.py` reads the set IDs from `packages/core/seed-labels.txt`.
2. `sources/dailymed.py` downloads the label XML through `sources/http.py`, which spaces
   out requests, retries temporary failures and limits the size.
3. `sources/spl.py` turns the XML into products and sections.
4. `sources/rxnorm.py` finds the general ingredient for each substance code.
5. `ingestion.py` saves everything in one transaction, or records why it could not.

The API reads the result through `catalog.py`, and Next.js shows it. The MCP server will
use the same `catalog.py` in Phase 7.

## Ideas worth knowing

**Medication, product and label are different things.** Metformin is an ingredient. A
500 mg extended-release tablet is a product. A label belongs to one manufacturer and can
cover several products. Mixing them up leads to answers about the wrong tablet.

**Idempotency.** Doing the same work twice has the same result as doing it once. Here a
unique constraint on label and version, plus a content hash, tells "already stored" from
"changed without a new version number".

**Row lock.** `SELECT ... FOR UPDATE` makes a second load of the same label wait. Other
labels are not affected.

**No network calls inside a transaction.** A slow service would otherwise hold database
locks and connections.

**Backoff with jitter.** Each retry waits longer, with some randomness so that many
clients do not all return at the same moment.

**Downloaded files are untrusted.** The XML parser refuses document type definitions,
which attacks use to expand a small file into a huge one. Nesting depth, response size
and unpacked archive size are limited too.

**Sections are identified by code.** Titles and numbers differ between labels, and older
labels have no numbers. LOINC codes such as `34070-3` (contraindications) are standard,
although some subsections only have a general code.

**Suggestions while typing.** Each keystroke cancels the previous request, and nothing is
sent until typing pauses for 150 ms. Without cancelling, a slow old answer could replace
a newer one.

## Interview questions

**Why keep the original XML?** To prove where a passage came from, and to parse it again
if the parser improves.

**How do you know the parser does not lose text?** On 30 real labels, every letter and
digit in the section text was also in the parsed result. That check ignores order and
punctuation, so tests cover the layout of lists and tables.

**What if two processes load the same label at once?** They take turns on a row lock. One
stores it and the others report it as unchanged. A test runs five at once on PostgreSQL.

**What if DailyMed is down?** Up to four attempts, then the failure is recorded and the
next label is tried. Versions already stored stay available.

**Why not match medications by name?** Names vary by salt, spelling and brand. The code
is exact, and if RxNorm gives no single answer we store no link instead of guessing.
