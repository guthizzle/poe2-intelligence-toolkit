---
id: R-0594
title: Source checks made while reviewing the ten most-used library pages
summary: PoB pin and harness data read while reviewing ten library pages: ES from life, exposure tick, rarity bases, tree lines.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/CalcDefence.lua, ConfigOptions.lua, ModParser.lua, src/Data/Bases, src/Data/ModItemExclusive.lua, src/TreeData/1_0/tree.lua
retrieved: 2026-12-22
game_version: 1.0.0
captured_by: thread "Review the most-used library pages"
---

## Capture

### Life gained as Energy Shield (players)

- `ModParser.lua` 6603: "as extra maximum energy shield" = `GainAsEnergyShield`.
- `CalcDefence.lua` 1405-1440: the amount added is `round(globalBase * rate / 100)`, where
  `globalBase` is the sum of BASE Life mods, before increased and more Life. It is added to the
  ES base, which the ES modifiers then multiply. This is player code; PoB has no monster version.

### Exposure

- `ConfigOptions.lua` 1885-1893: the generic "Is the enemy Exposed" ticks add 20 (pre-1.0 base),
  not 30.
- `ConfigOptions.lua` 2021, 2063, 2103: boss presets carry `ExposureEffectOnSelf` MORE -50
  ("MonsterUnique14"). `CalcPerform.lua` 3763-3768 multiplies exposure by it, rounding down.

### Rarity of Items on bases (Data/Bases; the bases are also in data/item-bases, client 1.0.0.4)

- Gold Amulet implicit (12-20)%; Gold Ring implicit (6-15)%; Treasured Blade (one hand sword)
  implicit (15-20)%; Golden Charm buff 15% for 1 s, "Used when you kill a Rare or Unique enemy".
- `UniqueLoreweaveAndvarius1CombinedWithBaseGoldRing`: (56-85)% with "Your other Modifiers to Rarity
  of Items found do not apply" (Loreweave's copy). Andvarius the ring has no such line.

### Tree 1.0 lines

- Avatar of Evolution: 5% of Physical Damage taken as Fire, as Lightning and as Cold (three lines).
- Altered Flesh: 15% of Physical, 20% of Lightning and 20% of Cold Damage taken as Fire.
- Chayula's Gift: +10% to Maximum Chaos Resistance; 20% of Physical Damage taken as Chaos.
- Chance to Poison appears on First Sting and Bond of the Viper only.

### Plague Bearer arithmetic (on R-0351's numbers)

- 42,044 average nova poison / 7.88 magnitude = 5,336. Plus the 3,465 hit = 8,801 if Magnitude does
  not apply to the nova's poison.

## Capture notes

Read by grep from the pinned PoB. The juiced boss sensitivity numbers in S-0239 were computed with
`tools/juice_boss.py` on the same day.
