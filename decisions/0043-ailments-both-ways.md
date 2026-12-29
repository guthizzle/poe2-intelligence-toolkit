---
id: "0043"
title: Ailments are checked both ways in the build check
summary: A ticked ailment counts for the share of the boss fight it is really up; what ailments do to you only warns.
status: working
date: 2026-12-29
---

## Context

PoB counts a ticked "enemy is Shocked" all the time, and the build check was content with any lightning damage or the word in a text. Nothing looked at
ailments on the character. The owner asked (chat, 2026-12-29) that builds account for both: how an ailment is applied, how often, how strongly
and what it triggers, and how every build deals with the ones put on it.

## Decision

- `tools/ailments.py` works both out from PoB's numbers against the juiced map boss, its raised ailment threshold and its own fight length included.
  `tools/build_check.py` runs it for every loadout, and `tools/charge_budget.py` counts charges that wait for an ailment.
- **Fails:** a ticked ailment that nothing puts on the boss, or that is up for less than half of the fight while over 5% of the DPS hangs on the gaps; a
  strength typed in above what the hits reach; a triggered spell that goes off less than once a fight; a gem that waits for an ailment the build can't make.
- **Warns:** the same with smaller losses; what works on packs only; and, from level 65, no answer to Freeze, Bleeding, Ignite or Poison.
  Corrupted Blood, Shock and Chill are named beside them. None of what is put on the character fails a build.
- "On you" takes a hit of half the largest one the character survives. A charm is only part of an answer, because it runs out.

## Consequences

- Some loadouts that passed now fail. The DPS that is really left stands in the finding.
- Assumed, not measured: evenly spaced hits, and each Freeze raising the next one's threshold by 500% for 14 seconds, adding up.
- Not covered: ailments from minions, totems and ground. No table says which monsters inflict Corrupted Blood.
