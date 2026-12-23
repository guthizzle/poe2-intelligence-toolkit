---
id: "0016"
title: A build's trade links are made by one tool from its PoB file
summary: tools/shopping_list.py makes a build's trade links per stage, resistances capped, with no trade searches.
status: accepted
date: 2026-12-21
---

## Context

The owner (2026-12-21) asked for an automated way to generate the
per-stage trade link list that had just been made by hand for the Frenzy
Spiral build. The handmade list took about 15 minutes and had these faults:
items capped at the stage's end level instead of its start, one ring from 1
divine beside a near-identical one from 2 chaos, "3 of 4 mods" searches that
don't make a resistance-capped set, and no regard for base type, evasion,
energy shield or armour (owner: the lists ignored base type and energy shield, evasion or armour).

The trade site limits searches per connection, so a list must not search it:
links have to be right by construction.

## Decision

- `tools/shopping_list.py` makes no trade searches, and no thread tests links on
  the trade site. Links are right by construction, from data/trade, data/item-mods
  and data/item-bases.
- PoB decides which mods and rolls matter, by removing each mod and measuring.
- Resistances are spread over every rare instead of copied from the plan. In the
  listings the first version collected, level-25 armour with all three was almost
  never listed and cost divines. Cheap resistance runes take their part first.
- PoB then wears the poorest copy every link allows, all at once, and the minimums
  are tightened until resistances, attributes and Spirit hold.
- Each item gets a good link and a looser one.

## Consequences

- One command, no browser, about a minute for three stages.
- Prices and listing counts are unknown; a link can come up empty. The looser
  link is the answer to that, then `--from` with a later level.
- With the build's `.build` file (`--timeline`) the set is checked at every level,
  with act penalties by level (mechanics/resistances, assuming you enter an area 4
  levels under it). Without one, only at each stage's end.
- Buyers have to socket the listed runes, or resistances fall short.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
