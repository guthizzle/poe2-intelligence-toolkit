---
id: R-0201
title: PoB 0.27.0 code paths for self-hits, ES/MoM order, spell block, evade/deflect, leech rate; MoM and Turtle Charm text by tree version
summary: PoB: self-hits get armour+res; ES before MoM mana; MoM takes bleed/poison; spell block = block; MoM text same 0.1-1.0.
source_type: pob-data
source_url: pob:fe64d19:src/Modules/CalcOffence.lua, src/Modules/CalcDefence.lua, src/Modules/Data.lua, src/TreeData/*/tree.lua, src/Data/StatDescriptions/skill_stat_descriptions.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: defences sweep (thread session)
---

## Capture

Pinned PoB PoE2 0.27.0, commit fe64d19 (2026-12-20).

Self-hits (`CalcOffence.lua` 109-155, `selfHitHandlers`):
- Handlers for "Heartbound Loop" (physical, from `HeartboundLoopSelfDamage`,
  item text e.g. "1000 Physical Damage taken on Minion Death"), "Trauma"
  (Physical, `TraumaSelfDamageTakenLife` x Trauma stacks) and "Sacrificial
  Flame" (Fire, Infernal Step's `take_x_fire_damage_per_sacrificial_flame_stack_on_skill_use`).
  Forbidden Rite self damage (`FRDamageTaken`) is added to the same "Self hit
  Damage" output (lines 6776-6786).
- All call `calcs.applyDmgTakenConversion` (`CalcDefence.lua` 369-429), which
  applies damage-taken-as conversion, increased/more damage taken (including
  `DamageTakenWhenHit`), resistances (`ResistWhenHit`), flat damage reduction
  and armour (`ArmourAppliesTo<type>DamageTaken`; physical is given 100 at
  line 1880) with the per-hit armour formula. It does not apply block, evasion,
  deflection or ES.
- Trauma stat text (`skill_stat_descriptions.lua` ~38258): "Gain 1 Trauma the
  first time this Attack Hits an Enemy\nTake {2} Physical Damage per Trauma
  when you gain Trauma\nTrauma lasts {1} seconds".
- Scold's Bridle (`Uniques/helmet.lua` ~307; stat text line 229652): "Take
  {0}% of Mana Costs you pay for Skills as Physical Damage" (item rolls
  25-100%). Parsed as `ManaCostAsPhysical`, which no Calc module reads.
- Other 1.0 "Take X Damage when ..." texts: "Take {0} Fire Damage when you
  Ignite an Enemy", "Take {0} Physical Damage when you use a Movement Skill",
  "Take {0} <type> Damage when you Shift into or out of Nightmare".

Pool order (`CalcDefence.lua` 545-640): per damage type, Aegis, then Guard,
then Energy Shield (minus bypass; chaos x2), then the MoM share from mana
(`MoMEffect` = shared + type-specific "DamageTakenFromManaBeforeLife", max
100%), then life. Degen (`CalcDefence.lua` 3955-3976): for a type that
bypasses ES (bleed/poison), the bypassed part goes `takenFromMana`% to mana
and the rest to life; non-bypassed degen hits ES, then the MoM share.

Block (`CalcDefence.lua` 1005-1061): `SpellBlockChance` = `BlockChance` +
any spell-only block mods, capped at the same maximum; with no spell-only mods
spell block equals block. `BlockChanceCap = 90` is hard-coded in `Data.lua`
261 (not a client constant).

Evade and deflect (`CalcDefence.lua` 33-60): monster-vs-player chance to hit
= `1 - 0.95 x E / (E + 4 x Acc)`, clamped 5-100; player-vs-monster
`1.25 x Acc / (Acc + 0.3 x E)`. `EvadeChanceCap` =
`DefaultMaxEvadeChancePercent` (95). Deflect: not-deflected =
`Acc / (Acc + 0.12 x DR) x 150 - 50`, i.e. deflect = `150 x (1 - Acc/(Acc +
0.12 x DR))`, capped 95. `DeflectEffect` = `BasePercentDamageDeflected` (40).
`ArmourRatio = 10` is hard-coded (`Data.lua` 269).

Leech (`CalcOffence.lua` 4835-4840, 5342-5352; `Data.lua` 276-277): base
duration 1 s divided by the `LeechRate` modifier; over-time leech rate =
instance amount / duration x min(active instances, 1). No maximum-leech-rate
cap is modelled; `LeechDmgCap` = `EffectiveMaxDamageForLeech` (40,000).

Tree text by version (`TreeData/<v>/tree.lua`):
- Mind Over Matter in 0_1, 0_2, 0_3, 0_4, 0_5 and 1_0: "All Damage is taken
  from Mana before Life" / "50% less Mana Recovery Rate" (identical in all).
- Turtle Charm: 0_1 "35% less Block chance" / "Can Block Damage from all Hits
  while Shield is not Raised"; 0_2 "25% less Block chance" / same second line;
  0_3 to 0_5 "You take 20% of damage from Blocked Hits" / "Maximum Block chance
  is 75%"; 1_0 "You take 15% of damage from Blocked Hits" / "Maximum Block
  chance is 75%".

## Capture notes

PoB is a model, not the game; code paths show what PoB assumes. Line numbers
are from fe64d19.
