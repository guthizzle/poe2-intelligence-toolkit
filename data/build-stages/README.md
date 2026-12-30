---
id: D-build-stages
title: The stages of a build, and what a character has at each level
summary: Build stages by level (1-20, 20-40, 40-60, 60-80), then map tiers, full juice, super; quest points and penalty by level.
game_version: 1.0.1
rows: 16
source: decision 0062 (the stages), R-0731 (the levels), via tools/build_stages.py
updated: 2026-12-30
---

Read it with `python tools/build_stages.py`, the agent tool `get_build_stages` or the tables `build_stage` and `level_step`. Tools ask `tools/build_stages.py`, never these files.

## Schema

`stages.tsv`: `id`, `name` (how a loadout's name begins), `from_level` and `to_level`, `level` (what gems, gear and points are judged at; for a map stage only the usual
one, a loadout's own name decides; 82 and 85 for tiers 1-5 and 6-10 are our guess, players in R-0731 were often through them by 80), `boss` (preset of `tools/juice_boss.py` it is judged against, empty in the campaign), `about`.

`steps.tsv`: from `level` on, `quest_points` passive points from quests and `penalty` percent to fire, cold and lightning resistance. Act 5's end (60) is still to be
confirmed. Rewards count from the end of an act, and the penalty of the next act from the same level.

## How it is built and refreshed

By hand, as these are choices and measured levels. After a change: `python tools/datasets.py stamp data/build-stages`.
