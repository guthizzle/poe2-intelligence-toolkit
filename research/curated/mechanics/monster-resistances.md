---
id: mechanics/monster-resistances
title: Monster life and resistances
summary: What monsters resist by rarity and level: resistant bosses go from 30% to 90% at area level 76; look one up.
domain: mechanics
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0562, S-0616]
updated: 2026-12-31
reviewed: pending
---

## In short

Look a monster up: `python tools/monsters.py "<name>" --level <area level>`. Most have no resistance. One that resists your element
hurts far more as a map boss than anywhere else: 30% in the campaign, 50% from area level 64, **90% from area level 76** [S-0562].

## Numbers

| Entry (fire, cold or lightning) | Normal | Magic | Rare | Boss below 64 | Boss 64 to 75 | Boss 76+ |
|---|---|---|---|---|---|---|
| Major resistance | 75% | 60% | 50% | 30% | 50% | 90% |
| Minor resistance | 30% | 30% | 30% | 15% | 20% | 45% |
| Minor weakness | -30% | -30% | -30% | -15% | -15% | -15% |
| Major weakness | -50% | -50% | -50% | -30% (fire -15%) | same | same |

All of a monster's entries count, so one can resist fire and be weak to cold. An entry for all three elements at once doesn't rise
with level: 30% on a boss. Chaos resistance is rare: The King in the Mists reaches 60% from level 50, but the version met in
maps has none. [S-0562]

Life of a normal monster is the base for the area level times its own multiplier; a boss has 29 times that, before map modifiers,
tablets and Delirium [S-0562]. **A share of that is energy shield, not life**, where `tools/monsters.py` names one: 20% on Asinia or Ignagduk leaves 80%
as life, measured on 17 boss fights [S-0616]. Poison and bleeding, which skip energy shield, need only get through the life. For a juiced map boss use `tools/juice_boss.py`.

## Pitfalls

- **Path of Building's Spectre list drops the second resistance** of a monster that has two. A Spectre can have a resistance or a
  weakness it doesn't show [S-0562].
- A build with one damage type needs a way to lower resistance for the bosses at 90%: exposure, curses or penetration.
- Whether the values step or slide between levels 64 and 76 isn't in the client table; the tool steps (unverified).

## Open questions

None open.
