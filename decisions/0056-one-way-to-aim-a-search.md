---
id: "0056"
title: One way to tell every build search what to keep and what to aim for
summary: Every build search obeys the same words for what to keep, ban, raise and hold, given as arguments or saved under a name.
status: working
date: 2026-12-29
---

## Context

Agents wrote their own search scripts because the tools couldn't be told "keep these passives or these rares and improve the rest", nor to aim at
anything but damage. Each tool had options of its own for a part of it. The owner agreed (chat, 2026-12-29) that this is needed, and asked whether
it could be arguments or something set once.

## Decision

- `tools/aims.py` holds the words and what they mean: `--keep` and `--ban` with the kind of thing they name, `--goal` and `--hold` as formulas. The tree, gear,
  support and quick build searches read them from there. None has a meaning of its own for them.
- Both ways work. A set saved under a name (`aims.py set`, or the agent function `save_search_aims`) is rows in `search_aim` and `search_aim_line`, and `--aims "<name>"` uses
  it on any search. Words beside it are added.
- A line that fits nothing in the build is refused before the search. A search names the lines it has no part in.
- A line to hold that falls short costs score instead of forbidding the try, so a search can start from a build that doesn't meet it yet. The result says whether each was reached.
- A goal takes the place of Full DPS in the score. What a loadout must keep (resistances, attributes, Spirit, mana) counts as before.

## Consequences

- A new search takes `aims.option` and `aims.of`, and adds no word of its own for keeping or aiming.
- A number that PoB doesn't show can't be a goal. It needs a fight simulation or a number added to `tools/formula.py`.
