---
id: "0015"
title: Passive trees are built from weights learned from our own PoB runs
summary: tools/tree_weights.py learns node values from every PoB run (ledgers/pob-deltas); ladder share is only a prior.
status: accepted
date: 2026-12-21
---

## Context

The owner (2026-12-21) asked for a weighting system for passive clusters, from
power and popularity, so agents build trees faster than checking every
number in PoB. Asked whether it was a good idea first, the owner then added that it could be built from our own PoB runs, so it learns as it goes and that it amounts to build-making experience, and approved
the learned-ledger version (explicit yes).

Before this, tree work meant a throwaway headless PoB optimiser rebuilt per
thread (memory: one-shot study), reloading the build XML for every
candidate (about 0.3 s each), greedy and noisy, and nothing it measured was
kept.

## Decision

- `tools/pob_headless.py` sets up PoB at the commit pinned in
  `vendor/pob-poe2.lock` (full checkout in `vendor/pob-poe2-full`, LuaJIT
  2460b3ff, lua-utf8 shim) and runs one long-lived PoB process. Node changes
  go through PoB's own tooltip calculator (`GetMiscCalculator` with
  `addNodes`/`removeNodes`), about 13 ms each, nothing written to the build.
- `tools/tree_weights.py` measures builds (`measure`), ranks candidate
  notables and keystones for a build (`rank`), and hill-climbs a tree with a
  ranked shortlist plus one full-scan check when the shortlist stalls
  (`optimise`). Every measurement is appended to `ledgers/pob-deltas.jsonl`
  (decision 0014's shared PoB-deltas ledger, `change_kind:
  passive-cluster`), so each run teaches the next.
- Weights are per context, never one number per node: rows carry the
  build's tags (main skill, ascendancy, skill types, damage types, ailments,
  crit, minion) and the ranker weighs rows by tag similarity.
- Ladder popularity (poe.ninja heatmaps, R-0046) is only part of the
  cold-start prior, blended away as learned rows build up. It never outranks
  a measurement, so trees aren't pulled toward the meta (the owner wants builds
  nobody plays).
- PoB stays the judge: the shortlist only decides what PoB is asked about.
  Bossing is still judged with `tools/juice_boss.py`; capped elemental
  resistances may not drop in any accepted swap.

## Consequences

- Benchmarks (research/curated/build-craft/tree-weighting.md, R-0323):
  shortlist accuracy rose from 30% to 57% of the true best five candidates
  as the ledger grew from 0 to 21 other builds; the optimiser needs far
  fewer PoB checks for most of the full scan's gain.
- The ledger grows about 40 to 300 rows (20 to 160 KB) per measured build.
  Zero-value candidates share one row per run to keep it small.
- Each patch: rows are tagged `game_version`; the ranker ignores rows from
  other versions, so a patch starts the learning again from the prior plus
  any re-measured builds.
- Support gems and gear mods can use the same ledger (`change_kind:
  support | gear-mod`) when a tool measures them.
