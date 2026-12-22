# 12. Find nearby stores in our own copy of the store list

Date: 2026-12-21. Status: accepted.

## Context

Readers want the closest store from their current location. A location is sensitive, more so next
to a symptom.

## Decision

- `rxassist-stores` downloads the CVS, Walgreens and Walmart stores that
  [All the Places](https://www.alltheplaces.xyz) collects and gives away (CC0), and replaces the
  `stores` table in one transaction. A list with fewer than 1,000 stores stops the load.
- The browser asks the reader for permission after a click. If it was given before, stores load
  without a click.
- The location goes to our API in a request body, is used for one query, and is not stored or
  logged by the app. No outside service gets it from us.
- PostgreSQL calculates the distance to all 19,750 stores for each request.

## Consequences

- Distances are straight lines. Driving is longer.
- The list ages. A store may have closed since it was collected, so the page links to the store's
  own page for its hours. Run the command again to refresh it.
- The source does not say which Walmart stores have a pharmacy, so prescriptions show only CVS
  and Walgreens.
- Browsers share a location only with HTTPS sites and localhost. Any deployment needs HTTPS.
- A "Directions" link opens Google Maps with the store's address, not the reader's location.
- Stock is still checked on the store's own site.

## Alternatives

- **OpenStreetMap's public search service:** always current, but it would receive the reader's
  location, and the server we could use was down when we tried it.
- **PostGIS:** has a real distance index. One request takes about 0.08 seconds without it, so it
  is not needed at this size.
