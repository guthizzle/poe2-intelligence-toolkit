---
id: "0006"
title: Build the item base and mod catalogues from the RePoE client export, with poe2db weights
summary: Bases and mod pools come from RePoE/dat-export (client 1.0.0.4); spawn weights from a dated poe2db snapshot.
status: accepted
date: 2026-12-15
---

## Context

The owner asked for every item base and every mod that can roll on each base (1.0.0). PoB 0.25.0
(the pin) still has 0.5 mod data. The RePoE PoE2 export (repoe-fork/poe2) is a direct client
dump at 1.0.0.4 with bases, mods, spawn tags and runes, but its spawn weights are only 1/0.
poe2db shows per-class pools with real weights for about half the classes.

## Decision

- Pin both client sources (repoe-fork/poe2 and repoe-fork/dat-export) by commit in
  `vendor/repoe-poe2.lock`. `tools/repoe_items_capture.py` fetches them (git-ignored checkouts
  in `vendor/repoe-poe2/`, `vendor/dat-export/`) and lands a filtered jsonl as raw (R-0038).
- `tools/poe2db_modpools.py` lands a dated poe2db snapshot of the pool pages (R-0039).
- `tools/item_catalogue_build.py` builds `data/item-bases/` and `data/item-mods/` from the two
  raw files. The client export decides which mods a base can roll (first-match spawn tag rule,
  domain must match); poe2db adds weights, essence-per-pool lists and the 1.0 special pools.
- Bases with an identical mod set share one pool file, so a lookup reads one file.

## Consequences

- Pool membership was checked against poe2db: prefix plus suffix counts are equal for 71 of
  the 87 pools that have a poe2db page (e.g. Body_Armours_str 144, Rings 203). The rest differ
  for known reasons (one poe2db page covers several pools: elemental staves and wands, shield
  attribute types, the cannon crossbow) except Mana Flasks, where poe2db lists 5 minion life
  recovery mods that the client's spawn tags exclude (flagged in S-0018).
- Weights are unknown where poe2db has none; the files leave them blank.
- On each patch: move the lock to the new export, land new raw snapshots, rebuild.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
