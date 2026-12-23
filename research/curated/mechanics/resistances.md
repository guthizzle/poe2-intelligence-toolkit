---
id: mechanics/resistances
title: Resistances, maximum resistances and damage taken as
summary: 1.0 resists: 75% max, 90% hard cap, -10% elemental per new act (-60% endgame), pen floor 0, exposure -30%, taken-as.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0227]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

## In short

Fire, Cold, Lightning and Chaos resistance each reduce that damage type, up
to a maximum of 75% by default; maximum resistance cannot exceed 90%.
Elemental resistances drop by 10% each time you reach a new act, for good:
0% in Act 1, -50% in Act 6, -60% in the endgame. Chaos resistance most likely
has no penalty [S-0227].

## How it works

- Resistance applies to hits and to damage over time of its type [S-0023].
- Uncapped resistance is the value before the maximum; overcapped is the part
  above the maximum. On you, overcap keeps you at the maximum when something
  lowers your resistances (curses, exposure on you) [S-0023].
- PoB truncates fractional resistances and floors resistance at -200% [S-0023].
- Penetration treats resistance as lower for that hit, down to 0% by default.
  Exposure lowers elemental resistances by 30% for 4 s (was 20% before 1.0)
  and can push them negative. It is 50% less effective on Unique monsters, so
  **-15% on a boss** (`mechanics/mitigation`) [S-0023].
- Maximum resistance sources in the 1.0 tree are small: +1% to +2% per
  notable (Tawhoa's Cultivation, Crystalline Resistance, Thaumaturgical
  Infusion); Forged in Flame makes maximum fire mods also grant maximum cold
  and lightning [S-0023].

## Damage taken as

- "X% of <type> Damage taken as <type>" shifts part of an incoming hit before
  mitigation; each part is then reduced by the new type's defences
  [S-0023].
- 1.0 tree examples: Chayula's Gift 20% physical as chaos; Molten Being 5%
  physical as fire; Altered Flesh 15% physical, 20% cold and 20% lightning as fire;
  Avatar of Evolution 5% physical as fire, as cold and as lightning [S-0023].
- Use it to move damage to the best-resisted type (for example physical to a
  capped element), or to spread one big hit over several defences.

## Numbers

- Default max 75%; hard cap 90%; floor -200% (PoB) [S-0023].
- Campaign penalty (client text: "You have reached a new Act and permanently
  received -10% to all Resistances"), matching PoB's config labels [S-0227]:

| Where you are | Act area levels | Elemental penalty |
|---|---|---|
| Act 1 | 1-15 | 0% |
| Act 2 | 16-31 | -10% |
| Act 3 | 33-45 | -20% |
| Act 4 | 46-53 | -30% |
| Act 5 | 54-60 | -40% |
| Act 6 | 61-64 | -50% |
| Endgame (maps) | 65+ | -60% |

- A poe2db table starts the -30% and -50% steps one area level earlier (45 and
  60). The penalty in each act is the same either way [S-0227].
- It applies when you first reach the act and stays; going back to an
  earlier act does not lift it [S-0227].
- Chaos: the client string says "all Resistances", but the glossary says
  elemental, PoB applies it to elemental only and 1.0 guides say chaos has
  none; taken as elemental only (`likely`) [S-0227].

## Pitfalls

- PoB's resistance numbers assume the endgame penalty unless the config is
  changed; levelling builds need the right act setting.
- Chaos damage removes twice as much Energy Shield, so chaos resistance matters
  more for ES builds (`mechanics/energy-shield`).
- PoB's generic "enemy is Exposed" tick still uses the old 20%, so it gives -10%
  on a boss instead of -15% [S-0023].

## Open questions

None open. In-game check for chaos: note chaos resistance on the character
sheet in Act 1, then just after entering Act 2 with the same gear; unchanged
means no chaos penalty, 10 lower means the penalty covers chaos.
