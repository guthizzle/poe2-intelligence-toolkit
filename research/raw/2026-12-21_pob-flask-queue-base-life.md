---
id: R-0253
title: PoB 0.27.0 lines on flask queueing, base life/mana and the resistance penalty config
summary: Enduring Elixirs "Life Flask Effects do not Queue"; mana twin stat; Life 16+12/level, Mana 30+4/level, +2 per Str/Int.
source_type: pob-data
source_url: pob:fe64d19:src/TreeData/1_0/tree.lua ; src/Data/StatDescriptions/stat_descriptions.lua ; src/Modules/CalcSetup.lua ; src/Modules/CalcPerform.lua ; src/Data/Misc.lua ; src/Modules/ConfigOptions.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: sweep agent (flasks/charms, Spirit, classes, campaign, resistances)
---

## Capture

- `TreeData/1_0/tree.lua` 117122-117136: Pathfinder notable "Enduring Elixirs"
  (stringId AscendancyRanger3Notable6), stats: [1] "Life Flask Effects are not
  removed when Unreserved Life is Filled", [2] "Life Flask Effects do not Queue".
  The same node text is in the 0_1 to 0_5 trees.
- `Data/StatDescriptions/stat_descriptions.lua` 185986: stat
  `mana_flask_effects_not_removed_at_full_mana` displays "Mana Flask Effects are
  not removed when Unreserved Mana is Filled\nMana Flask Effects do not Queue".
- `Modules/CalcSetup.lua` 971-972:
  `modDB:NewMod("Life", "BASE", data.characterConstants["life_per_level"], "Base", { type = "Multiplier", var = "Level", base = 16 })`
  and the same for Mana with `mana_per_level` and `base = 30`. ModStore applies
  a Multiplier tag as `value * mult + (tag.base or 0)` (Classes/ModStore.lua 566).
- `Data/Misc.lua` 293-294: life_per_level 12, mana_per_level 4;
  strength/dexterity/intelligence_per_level 0.
- `Modules/CalcPerform.lua` 701-719: Life +2 per Strength (1 with
  HalvesLifeFromStrength), Mana +2 per Intelligence, Accuracy per Dexterity.
- `Modules/CalcSetup.lua` 975: Spirit BASE 0.
- `Modules/ConfigOptions.lua` 43: resistance penalty list "Act 1 (0%)", "Act 2
  (-10%)", "Act 3 (-20%)", "Act 4 (-30%)", "Act 5 (-40%)", "Act 6 (-50%)",
  "Endgame (-60%)"; CalcSetup 982-984 applies it to Fire, Cold and Lightning only.

## Capture notes

- PoB has no flask queue model; the lines are game text PoB carries.
