---
id: R-0263
title: PoB 0.27.0 headless: Repulsion Wave poison chance per unique; PoB base history for 1.0 notes mismatches
summary: PoB 0.27.0: Repulsion Wave poison chance per unique (Plaguefinger, Murkshaft yes); pre-1.0 base values.
source_type: pob-data
source_url: pob:fe64d19:src/Data/Skills/other.lua; pob:fe64d19:src/Modules/CalcActiveSkill.lua; pob:fe64d19:src/Data/ModBloodmarked.lua; pob:fe64d19:src/Data/Bases/crossbow.lua; pob:fe64d19:src/Data/Bases/body.lua; pob:d6633d64^ (pre-1.0 export parent):src/Data/Bases/*.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: sweep agent (skills and items)
---

## Capture

### Repulsion Wave (other.lua L14428-14520)
- `CurseOfRepulsionShockwavePlayer` "Repulsion Wave": Attack, Hit, Area, Triggered, Physical, UseGlobalStats,
  NoAttackOrCastTime, NonWeaponAttack, Cooldown. baseFlags area, nonWeaponAttack. Stats set its own
  `main_hand_weapon_minimum/maximum_physical_damage` and `replace_main_hand_unarmed_attack_stats_with_nothing_type`.
- CalcActiveSkill.lua L620: `if skillFlags.attack or skillFlags.nonWeaponAttack then skillModFlags = bor(..., ModFlag.Attack)`.

### Headless run (Repulsion 20/0, Repulsion Wave selected, one unique equipped at a time)
| Gear | Wave PoisonChance | Wave crit |
|---|---|---|
| none | none | 6 |
| Plaguefinger | 25 (average of 20-30) | 6 |
| Warmonger Bow + Murkshaft | 25 | 6 |
| Splinter of Lorrata | none | 6 |
| Apep's Supremacy | none | 6 |
| Icefang Orbit | none | 6 |
| Plaguefinger + Warmonger Bow + Murkshaft | 50 (chances added) | 6 |

### Bloodmarked mod (ModBloodmarked.lua L34)
- `ConquerorsBowPoisonOnHit1`: Suffix "of Blood", "Always Poison on Hit with Attacks", level 65,
  weightKey bow 1 / default 0, modTags poison, conquerors_karui_mod, chaos, attack, ailment.

### Bases: 0.27.0 vs pre-1.0 (parent of commit d6633d64 "1.0 Export (#2725)")
- Gemini Crossbow: pre-1.0 AttackRateBase 1.6, ReloadTimeBase 1.1; 0.27.0 1.55, 0.8.
- Runeforged Bombard Crossbow: pre-1.0 1.65, reload 0.75; 0.27.0 1.55, reload 0.75.
- Enlightened Robe: pre-1.0 req level 68; 0.27.0 73. Conqueror Plate and Corvus Mantle: pre-1.0 68.
- FourQuarterstaff13: pre-1.0 "Wyrm Quarterstaff" (req level 65); commit d6633d64 renames it to
  "Aeonic Quarterstaff".

## Capture notes

Same headless setup as R-0260. PoB's flag handling is its model of the game, not game data.
