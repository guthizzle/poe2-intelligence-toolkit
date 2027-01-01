---
id: "0074"
title: Enablers are tried with what they switch on
summary: A search tries what brings a state about together with what waits for it, at the state's share of a fight.
status: working
date: 2026-12-31
---

## Context

The owner (2026-12-31): items that enable a build, such as Constricting Command, reversed Blind or igniting yourself, never weighed in when the tools chose gear and trees.
Path of Building counts nothing for a line whose state is off, and the searches change one thing at a time. The enabler alone lost to a good rare, and its payoffs alone gave nothing.

## Decision

- What brings a state about and what it switches on are tables (`condition`, `condition_enabler`, `condition_payoff`), read from the game's own lines with Path of Building's reader.
  A line it can't read is sorted by its words and marked so. Nobody writes these pairs by hand.
- How much of a fight a state holds is a table too (`condition_uptime`), for a boss and for packs, each row with its reason and whether it was measured, stands in the game's
  text or is an estimate. Without a row it counts half and says so.
- A state that needs you within a few metres counts for as much of its share as the kind of main skill is played that close (`close_play`): all of it for melee, nearly all for grenades
  and novas, half for what hits from afar.
- `packages.py rank` measures each enabler with the payoffs near the tree, against the same build with as many changes of its own. `quick_build.py search` then gives the best two
  their own gear and tree, and keeps one only when the whole build scores better. Near misses get that search as well, since other gear can win resistances back.
- Each try is saved with why it won or lost (`package_try`), and each look at a build (`package_look`). The build check warns about a finished build without one; a campaign stage never asks for it.
- Skills are compared with their best enabler: `skill_test.py` gives the best start of each skill a glance (about half a minute), and its table ranks by it. `search --quick` prints the same for an idea.
- What the build's own hits do counts as an enabler, at the share `ailments.py` works out: a skill that shocks needs nothing bought for it.
- `skill_brief.py` goes from a skill's tags to the states that switch something on for such a skill, also those its text never names.
- An enabler whose share nobody settled gets one of the full tries at half the fight. It never stays in the build by itself: it is saved beside it, with the share from which it wins.

## Consequences

- A search takes some minutes longer. `--packages 0` leaves this out and `--quick` never does it.
- Modifiers and runes on a worn rare and skills cast beside the main one are tried too. A skill costs the time of its casts and is one more button, so the result names it.
  Corruptions (a gamble) and warcries are only listed.
- Most shares are estimates. One that decides between two builds has to be looked at in the game first.
