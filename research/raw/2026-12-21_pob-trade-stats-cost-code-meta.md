---
id: R-0222
title: PoB 0.27.0 trade-site meta grants, Cast on Melee Kill/Stun data and the cost calculation code
summary: PoB: trade API lists 13 grantable trigger skills; Melee Kill/Stun naturalMaxLevel 1, 0.2 s cooldown; cost order code.
source_type: pob-data
source_url: pob:fe64d19:src/Data/TradeSiteStats.lua, src/Data/Gems.lua, src/Data/Skills/act_str.lua, src/Data/StatDescriptions/skill_stat_descriptions.lua, src/Modules/CalcOffence.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Sweep agent (meta gems, triggers, charges, remnants, skill costs)
---

## Capture

- `TradeSiteStats.lua` (the official trade site's stat list) has "Grants
  Skill: Level # X" for these meta skills only: Barrier Invocation, Cast on
  Block, Cast on Charm Use, Cast on Critical, Cast on Dodge, Cast on Elemental
  Ailment, Cast on Minion Death, Elemental Invocation, Feral Invocation,
  Reaper's Invocation, Spellslinger (also "Grants Skill: Spellslinger"), Thundergod's Wrath and
  Storm Caster (lines 46226-47171; 216 "Grants Skill: Level #" lines in all). No line for Cast on Melee Kill, Cast on
  Melee Stun, Curse on Block, Cast on Shock/Freeze/Ignite, Cast on Death, Cast
  when Stunned, Cast when Damage Taken or Cast while Channelling. A legacy
  "+# to Level of all Cast on Shock Skills" line exists (4453).
- `Gems.lua` 5803-5825: Cast on Melee Kill `Tier = 0`, `naturalMaxLevel = 1`.
  `act_str.lua` 2495-2560: `fromItem = true`; levels `[8] = { levelRequirement
  = 26, spiritReservationFlat = 60 }`; constant stat
  `cast_on_melee_kill_gain_X_centienergy_per_monster_power_on_melee_kill` 300.
  Support: `addSkillTypes = { Triggered, Cooldown }`, `levels = { [8] = {
  cooldown = 0.2, storedUses = 1 } }`, `trigger_meta_gem_damage_+%_final` 50.
  Cast on Melee Stun: `..._on_stun` 200, `..._on_heavy_stun` 1000.
- `skill_stat_descriptions.lua` 15409-15456: the melee kill/stun stats print
  "Gains {0} Energy when you kill an enemy with a Melee Hit" and "Gains {0}
  Energy per enemy Power when you (Heavy) Stun an enemy with a Melee Hit"
  with no divide handler. The Reaper's Invocation stat
  `melee_kill_invocation_gain_X_centienergy_per_monster_power_on_melee_kill`
  (3000) uses `divide_by_one_hundred_2dp_if_required` (line 28047), printing
  30 per Power.
- `CalcOffence.lua` 2420-2560 (cost): "Support cost multipliers are
  calculated first and rounded down after 4 digits" (`mult =
  floor(More(SupportManaMultiplier), 4)`); base cost plus `ManaCostBase`
  extras (Archmage's % of max Mana) is multiplied by `mult` and floored;
  then x (1 + increased), x each "more" of that resource, x generic "more
  Cost" (each step floored when raising, ceiled when lowering); then divided
  by cost efficiency; upfront costs rounded ("The game stores upfront
  resource costs as whole numbers after efficiency"); then flat `Cost`
  totals added.

## Capture notes

PoB data files are generated from the client; the trade stat list is the
official trade API's. CalcOffence is PoB's model, not game text.
