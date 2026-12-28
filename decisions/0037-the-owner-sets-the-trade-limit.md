---
id: "0037"
title: The owner sets the limit on trade requests
summary: 200 requests in 6 hours stays the default; the owner can set another number, for good or until a time, in the ledger.
status: accepted
date: 2026-12-28
---

## Context

The limit of 200 in 6 hours was a number in the code. The site's own replies allow 600 searches and 1,000 readings in 3 hours, so the
owner asked to lift our limit for one run and to raise the normal one substantially (project chat, 2026-12-28).

## Decision

- `limit <requests> --total <requests>` keeps the owner's numbers in the ledger, with their words. With `--until` they hold for that long
  and the lasting ones come back by themselves. A new installation starts at 200 and 360.
- `--pace` sets the most requests in 5 minutes, 12 unless the owner says otherwise and never over 36, which is 60% of the 60
  searches the site allows. It is what decides how fast a run goes: a search costs 5 to 10 requests.
- The stop at 60% of the site's own long counts, the allowances and every other stop stay as they are.

## Alternatives

- A higher default for everyone: every installation would carry more risk without its owner having chosen it.
- Changing the code for a run and back: easily forgotten, and nothing records who allowed it.

## Consequences

- More automated searches mean more risk for the account: staying under the site's limits doesn't make them allowed (S-0551).
