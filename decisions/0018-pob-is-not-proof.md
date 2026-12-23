---
id: "0018"
title: Path of Building never proves that something exists
summary: "PoB never proves something exists: builds must pass tools/obtainable.py, and searches use its allowed lists."
status: accepted
date: 2026-12-22
---

## Context

The skill sweep and four shipped builds used supports that 1.0 removed (Fire
Penetration II, Pinpoint Critical). PoB still lists them so that old builds
open. Checking further found crossbows with 28% attack speed (the most a
crossbow can roll is 19%), a talisman with +5 to all attack skills (+3 is the
most) and bows with two-handed damage rolls. `data/skill-gems-1_0` and
`data/item-mods` already had the right answers; no tool read them.

The owner (2026-12-22): PoB contains many things that are not in the game, so check against game knowledge.

## Decision

- The harness data decides what exists: gems from the 1.0.0 notes, uniques,
  bases and modifier pools from the 1.0 client data, passives from the 1.0 tree.
- `tools/obtainable.py` checks a whole build. A build that fails is not quoted,
  shipped or shown. `tools/support_check.py` runs its gem check as well.
- A search or optimiser starts from `obtainable.py --allowed ...` and the base's
  modifier pool, so removed things never enter it.
- No data means UNCONFIRMED: fill the gap before relying on the thing.

## Consequences

- Items exported from the game (they carry a "Unique ID") are trusted.
- Unique roll ranges, affix counts and passives in .build files are not checked.
- After each patch, rebuild the gem, unique and item data first, or the checker
  goes stale with them.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
