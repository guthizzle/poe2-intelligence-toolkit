---
id: items/modifier-tiers
title: Modifier tiers: what item level unlocks them
summary: T1 is best. Item level caps the tier: 75 opens the top tier of 55% of families, 80 77%, 82 all. Table of key mods.
domain: items
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0018, S-0244]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A modifier comes in tiers; **T1 is the best**. A tier can roll only on an item whose **item level** is at least the
tier's level [S-0018]. Item level **82** opens everything. For most items 75 to 81 is enough, and the exceptions are
few. On armour and jewellery: top elemental resistance, 35% movement speed, top all-attributes and top mana on amulets need 82.
Weapons and quivers have more: top % physical damage, top accuracy, +2 crossbow bolts, the top extra-arrow chance on bows,
top Spirit and ally damage on sceptres, and 36-40% projectile speed on quivers.

One base: `python tools/mods.py "<base>" <word> --floor <level>` gives tiers, weights and odds.

## How it works

- Each tier is its own modifier with its own level and weight. Better tiers are usually rarer: + levels on amulets weigh
  500, 250 and 100 for +1, +2 and +3 (D-item-mods).
- An item can't have two modifiers of one group: "+ Melee" and "+ Spell" levels exclude each other on an amulet.
- A Rare has up to three prefixes and three suffixes (jewels two and two), except on bases that move the split ([item-bases](item-bases.md)).
- **Greater** and **Perfect** orbs set a lowest modifier level (35 to 70), so low tiers can't come up:
  [currency](../crafting/currency.md).
- The number of tiers differs by slot. T1 life is 120-139 on a ring and 225-250 on a body armour.
- What a tier asks of the wearer: 80% of its level, [level-requirements](level-requirements.md).

## Numbers

Share of the 1,631 family-and-slot pairs whose T1 is open (D-item-mods, own count):

| Item level | 60 | 65 | 70 | 75 | 78 | 80 | 81 | 82 |
|---|---|---|---|---|---|---|---|---|
| T1 open | 22% | 28% | 32% | 55% | 69% | 77% | 90% | 100% |

| Modifier (where) | T1, item level | T2, item level |
|---|---|---|
| Life, body armour | 225-250, **80** | 200-224, 75 |
| Life, helmet and belt | 160-179, 65 | 140-159, 60 |
| Life, gloves, boots, amulet | 140-159, 60 | 120-139, 54 |
| Life, ring | 120-139, 54 | 100-119, 46 |
| Fire, cold or lightning resistance | 41-45%, **82** | 36-40%, 71 |
| Chaos resistance | 24-27%, **81** | 20-23%, 68 |
| All elemental, amulet | 17-18%, 80 | 15-16%, 68 |
| All elemental, ring | 15-16%, 68 | 12-14%, 54 |
| Movement speed | 35%, **82** | 30%, 65 |
| Rarity, prefix (ring, amulet, helmet) | 16-19%, 47 | 12-15%, 29 |
| Rarity, suffix (also gloves, boots) | 15-18%, 40 | 11-14%, 24 |
| Spirit, body armour | 57-61, 78 | 54-56, 65 |
| Spirit, amulet | 47-50, 54 | 43-46, 46 |
| + skill levels, amulet | +3, 75 | +2, 41 |
| + melee levels, gloves | +2, 41 | +1, 5 |
| % physical, bow and two-hand sword | 170-179%, **82** | 155-169%, 75 |
| Added physical, two-hand sword | 34-51 to 58-86, 75 | 27-41 to 46-69, 65 |
| Attack speed, two-hand sword | 26-28%, 77 | 23-25%, 60 |
| Attack speed, bow | 17-19%, 37 | 14-16%, 30 |
| Attack speed, gloves and quiver | 14-16%, 60 | 11-13%, 37 |
| Cast speed, wand | 28-30%, 80 | 25-27%, 70 |
| Cast speed, staff | 43-48%, 80 | 38-42%, 70 |

Every other modifier: `data/item-mods/pools/<slot>.md`.

## Pitfalls

- Trade sites and old guides may count tiers the other way round, with T1 as the worst. Here T1 is always the best.
- "Item level 82 or bust" wastes money on life, rarity or Spirit: those top out at 80 or lower.
- Sellers want T1-T2 in a wanted family; a high tier of an unwanted one is worth nothing: [item-value](item-value.md) [S-0244].
- Half the pools' weights are poe2db's or Craft of Exile's, and some are unknown: `python tools/mods.py --pools` says which.

## Open questions

- None open.
