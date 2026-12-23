---
id: D-passive-weights
title: Passive tree weights, summed up from Path of Building runs
summary: What each passive node added in PoB (% DPS and % effective life) per kind of build, averaged over 36,000 runs, 1.0.0c.
game_version: 1.0.0c
rows: 18254
source: tools/tree_weights.py combine
updated: 2026-12-23
---

`weights.jsonl`, one row per game version, build context (class, ascendancy, skill, damage tags), node and method:
the mean `dps_pct` and `ehp_pct`, the mean cost in points, and `runs`, how many measurements it averages.

These are Path of Building's numbers, not the game's. `tools/tree_weights.py rank|optimise` blends them with your own
runs (saved in your private `ledgers/pob-deltas.jsonl`) by how alike the builds are. How to use them:
`research/curated/build-craft/tree-weighting.md`. One node: `python tools/find.py --node "<name>"`.
