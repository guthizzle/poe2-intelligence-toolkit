---
id: "0062"
title: Builds have stages of 20 levels, then map tiers
summary: Levels 1-20, 20-40, 40-60, 60-80, then map tiers, full juice and super, each map stage against its own boss.
status: accepted
date: 2026-12-30
---

## Context

Builds had a stage per act or two, then early maps, midgame and endgame. The levels of the acts were often wrong and the owner has none to give. They asked (chat,
2026-12-30) for steps of 20 levels, up to 80, and map tiers after that.

## Decision

- The stages are rows of `data/build-stages/`, read through `tools/build_stages.py` by every tool. Quest points and the resistance penalty by level are there too, once.
- A stage's gems, gear and passive points are judged at the level that ends it. Rewards of an act count from the level at which the act ended in play, and so does the
  next act's resistance penalty.
- After 80: tiers 1-5, 6-10, 11-15, full juice (tier 16) and super investment, the owner's project rule. Waystone modifiers come in the same bands. In the log, every
  character that got to level 80 was through tiers 1-10 by then (R-0731), so a build that is already past them may leave the first two out.
- A map stage is judged against the map boss of its highest tier (5, 10 or 15; levels 60-80 as tiers 1-5), on a rare waystone with the six worst modifiers and no other
  juice; the full-juice boss (decision 0012) for the last two. Over 20 seconds fails.

## Consequences

- `build_check.py` warns about old names. Old builds still open and are judged by the level in their name.
- An older loadout between level 65 and 89 now meets a much weaker boss than before, so its boss time isn't comparable with earlier checks. The check names the boss.
