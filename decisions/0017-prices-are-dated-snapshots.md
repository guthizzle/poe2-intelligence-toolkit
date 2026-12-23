---
id: "0017"
title: Prices are dated snapshots, and everything else points to them
summary: Every price is a timed row under data/prices, never overwritten; the newest is used, averages are context.
status: accepted
date: 2026-12-22
---

## Context

The owner (2026-12-22): store prices as snapshots, like the meta data, because they drift or jump, and averages of snapshots inform, but accuracy needs current data. Craft files and pages had prices typed in, and a second
poe.ninja capture on one day would have overwritten the first.

## Decision

- One store, `data/prices/`: poe.ninja snapshots by capture time, and an append-only `trade.tsv` per day
  for trade searches, sales and tablets, each row with its own time, league, source and sample.
- Craft files name a price; the tools read the newest one and print its age.
- Averages exclude the newest price, halve a price's weight per day of age, stay in one league and state
  how many prices and backfilled days they use. A newest price 30% or more off its average is flagged.
- Old after 12 hours, too old after 24, from measured moves (data/prices/README.md).

## Consequences

- `tools/prices.py diff` shows what moved and which crafts changed rank.
- `tools/check.py` fails if a saved row is changed or a craft names a price that doesn't exist.
- Pages go out of date more slowly, but a reader must run a command to see a price.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
