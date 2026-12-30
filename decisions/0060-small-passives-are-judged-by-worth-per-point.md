---
id: "0060"
title: Small passives are judged by worth per point
summary: A small passive may stand alone in a tree when PoB says it beats the best whole cluster in reach per point.
status: accepted
date: 2026-12-30
---

## Context

Searches once scattered small passives that led nowhere, so since 29 December every one had to come with a whole cluster, and `build_check.py` refused the rest. The owner
then showed where that is wrong (chat, 2026-12-30): clusters only tend to be worth more. On a Titan, whose Hulking Form strengthens small passives, two of them left out
gave about twice as much for a point as the best cluster in reach.

## Decision

- What a point gives decides, measured in PoB on the build itself with the way counted: `tools/small_passives.py`, one `judge` for the search and the check.
- The search lets a small passive end a branch when it gives 1.25 times the best whole cluster in reach, and at least half a percent of damage. It judges them again on the
  finished tree and gives filler back. The 1.25 and the half percent are our choice: they keep out passives that win only by a hair or by one setting.
- `build_check.py` passes one that beats the best cluster at all (`small-worth`) and fails the rest (`loose-small`). It scores damage, half as much for area, and 0.3 for
  effective life. A build with another goal gives a reason. For a `.build` file it measures in the dev files beside it.
- A second way to what the tree already reaches is given back at the end of a search, unless something the build needs would then be missing.

## Consequences

- A search asks PoB about a few hundred more trees.
- A tree may look less tidy than one of whole clusters. The result says for each such passive what it gives beside the best cluster.
