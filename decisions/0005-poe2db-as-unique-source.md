---
id: "0005"
title: Take 1.0 unique data from poe2db until Path of Building has it
summary: Uniques come from a dated poe2db snapshot (raw jsonl) built into data/uniques; PoB 0.5.5 uniques are the 0.5 side.
status: accepted
date: 2026-12-11
---

## Context

The owner asked for a catalogue of every 1.0 unique on 1.0.0 launch day. Path of
Building 0.25.0 ships the 1.0 passive tree but its unique files are still
the 0.5.5 export. poe2db.tw had the 1.0.0 notes, most 1.0 values and stub
pages for new uniques. It was not reachable from the cloud environment;
the owner approved adding `poe2db.tw` to the environment's allowed hosts.

## Decision

- `tools/poe2db_uniques.py` scrapes poe2db (stdlib only, HTML cached in
  git-ignored `vendor/poe2db/<date>/`) into a dated raw snapshot,
  `research/raw/<date>_poe2db-uniques.jsonl`, landed with its own raw entry.
  Snapshots are never overwritten; a refresh lands a new one.
- `tools/uniques_build.py` builds `data/uniques/` from one snapshot plus
  PoB's unique files (the 0.5.5 "before" side) and PoB's base list.
- Large raw captures may be machine-made files beside a short raw `.md`
  entry that describes them; the `.md` carries the id and front matter.
- When PoB ships 1.0 uniques, compare it against the latest snapshot and
  land the differences raw; switch the dataset's source if PoB is better.

## Consequences

- The dataset is only as complete as poe2db on the snapshot day; 44 uniques
  are name-only at first and need a refresh.
- poe2db is a community datamine, so `confidence` for claims sorted from it
  is `likely` unless the official notes say the same.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
