---
id: "0014"
title: Build-experience ledgers carry lessons between build threads
summary: ledgers/ holds verdicts, PoB-vs-game, combos, PoB deltas, upgrade prices, post-mortems, archetypes; tools/ledger.py.
status: accepted
date: 2026-12-21
---

## Context

Each build thread starts cold. The owner has given the same feedback more than
once (pitches that are rehashes or item gimmicks, setup-heavy builds,
PoB-ranked support swaps), PoB's known misses were rediscovered per thread
(Spark re-hits, banner auras, stat sets), and checked interactions lived in
thread notes nobody else read. On 2026-12-21 the owner approved six systems: a
verdicts log, prediction vs reality, a proven combos library, stat value per
currency, build post-mortems and archetype templates. For prediction vs
reality and post-mortems the owner will send in-game results whenever they come, so the
process has to be locked in before the data exists.

## Decision

- New root section `ledgers/`, modelled on `gaps/`: append-only JSONL
  ledgers (verdicts V-, predictions PV-, combos C-, pob-deltas PD-,
  stat-prices SP-) with one common row header (id, date, game_version,
  build, evidence, confidence, by), plus prose folders `postmortems/` (PM-)
  and `archetypes/` (A-).
- One tool, `tools/ledger.py` (stdlib), adds and validates rows and answers
  the queries agents need: `pitch-check`, `corrections`, `value`, `show`.
  `tools/check.py` validates every row and resolves its evidence ids.
- `pob-deltas` is shared with the passive-cluster weighting work
  (`tools/tree_weights.py`), which also records support and gear-mod deltas,
  so there is one ledger of measured PoB changes, not three.
- Stat value per currency reads prices from `data/prices/<date>/prices.tsv`
  (the item-value work) by key; rares and single mods carry an explicit
  price with a source.
- Rules: CLAUDE.md section 8c, agent brief point 13, review-checklist,
  governance/testing.md rule 10.
- Ledgers are not the library. New game knowledge still lands raw and goes
  through the pipeline; a ledger row cites it. Seeds came from R-0320 (the owner's
  verdicts and PoB misses from earlier threads), R-0100, R-0243 and curated
  pages.

## Consequences

- Pitches are checked against past verdicts before the owner sees them.
- PoB numbers come with known corrections; measured ratios accumulate as
  in-game tests are run.
- Ledgers grow without bound; queries keep agent context small, and nobody
  opens a whole `.jsonl`.
- Archetype templates must stay pointers to curated pages, or they will
  drift from the library.
