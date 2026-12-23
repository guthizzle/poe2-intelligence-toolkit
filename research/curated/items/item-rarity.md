---
id: items/item-rarity
title: Increased Rarity of Items found (1.0)
summary: Rarity comes only from gear in 1.0: affix caps per slot, Andvarius and uniques, idol, rune; 100%/150% budgets.
domain: items
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0243]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

## In short

In 1.0 no passive or ascendancy node gives increased Rarity of Items found,
so every point comes from gear (the owner's rule: 100% minimum, 150% ideal). A
rarity suffix rolls up to 18% on helmet, gloves, boots, amulet and rings; a
prefix up to 19% on helmet, amulet and rings. Andvarius (56-85%) is the
biggest single source. [S-0243]

## Numbers

| Source | Max | Slots / cost |
|---|---|---|
| Suffix "of Archaeology" (ilvl 40) | 15-18% | helmet, gloves, boots, amulet, rings |
| Prefix "Hoarder's" (ilvl 47) | 16-19% | helmet, amulet, rings |
| Corrupted implicit | 10-15% (upgrade 25-35%) | amulet, rings |
| Rabbit Idol | 12% | body armour socket |
| Legacy of Erian's Cobble rune | 10% (plus small all-round stats) | helmet |
| Andvarius | 56-85% | ring; -20% to all elemental res |
| Aurseize | 40-50% | gloves (lvl 16); lose 2% life on kill |
| Greed's Embrace | 30-50% | body; 20% reduced movement speed |
| Thief's Torment | 30-40% | ring; can't use the other ring |
| Gold Amulet base implicit | 12-20% | amulet base |
| Treasured Blade base implicit | 15-20% | one hand sword base |
| Gold Ring base implicit | 6-15% | ring base |
| Golden Charm | 15% for 1 s | when you kill a Rare or Unique |

All [S-0243]. Essence of Opulence guarantees the suffix on helmet, gloves, boots
and jewellery.

## Budgets

- Rare gear only, one rarity affix in each of 6 slots at ~16%: ~96%. Add a
  second affix on helmet, amulet or a ring to pass 100%.
- Andvarius (~70%) plus one suffix in 5 slots (~16% each) is ~150%; Rabbit
  Idol adds 12%. The cost is 20% elemental res to make up elsewhere.
- A Gold Amulet base adds 12-20% without using an affix, which is enough
  to lift ~96% over the 100% floor.
- Every rarity affix is a suffix or prefix not spent on life, ES, res or
  damage, so rarity competes with defence on helmet, boots and gloves first.

## Pitfalls

- Gravebind (20%) and Loreweave's copy of Andvarius turn off all your other
  rarity (the Andvarius ring itself doesn't) [S-0243]; The Wanderer forbids any.
- Greed's Embrace's 20% reduced movement speed fights the mapping-speed rule.
- Rarity on items is not map rarity: waystone and tablet mods give "more
  Rarity of Items found in this Area" separately (endgame/tablets-and-juice).

## Open questions

None. Prices: `python tools/prices.py show "<item>"` (dated snapshots).
