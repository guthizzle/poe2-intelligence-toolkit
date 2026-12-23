---
id: R-0260
title: PoB 0.27.0 Plague Bearer model, data and a headless run against a hand calculation
summary: PoB 0.27.0 Plague Bearer 1.0 data, nova model and headless run; matches a hand calculation.
source_type: pob-data
source_url: pob:fe64d19:src/Data/Skills/act_dex.lua; pob:fe64d19:src/Modules/CalcTriggers.lua; pob:fe64d19:src/Modules/CalcOffence.lua; pob:fe64d19:src/Data/SkillStatMap.lua; pob:fe64d19:src/Data/Misc.lua; pob:fe64d19:spec/System/TestTriggers_spec.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: sweep agent (skills and items)
---

## Capture

### Data (act_dex.lua L5480-5720)
- `PlagueBearerPlayer`: Buff, OngoingSkill, HasReservation, Persistent; 30 Spirit at every level.
  qualityStats `plague_bearer_gains_%_of_damage_from_inflicted_poisons` 0.1 per quality;
  altQualityStats `poison_effect_+%_vs_non_poisoned_enemies` 2.5 per quality.
  constantStats `plague_bearer_gains_%_of_damage_from_inflicted_poisons` 6; stats
  `plague_bearer_maximum_stored_poison_damage`, `base_deal_no_damage`.
- Cap by level: L1 65, L2 116, L3 195, L4 296, L5 432, L6 602, L7 828, L8 1124, L9 1497, L10 1980,
  L11 2589, L12 3359, L13 4335, L14 5555, L15 7092, L16 9029, L17 11451, L18 14457, L19 18213,
  L20 22886, L21 23858, L22 25868, L23 29481, L24 33951, L25 39480, L26 41454, L27 43526,
  L28 45702, L29 47988, L30 50388, L31 52905, L32 55551, L33 58329, L34 61245, L35 64308,
  L36 67524, L37 70901, L38 74445, L39 78167, L40 82074.
- `PlagueBearerNovaPlayer`: skillTypes Area, UsableWhileMoving, Nova, Physical, Chaos, Hit,
  UsableWhileShapeshifted; castTime 1. constantStats: `active_skill_base_area_of_effect_radius` 18,
  `plague_bearer_nova_area_+%_final_per_incubation_%` 6, `active_skill_hit_damage_stun_multiplier_+%_final` -80,
  `base_chance_to_poison_on_hit_%` 100 (plus movement-while-performing stats -70 / 160 / 50).
  stats include `active_skill_poisons_are_not_stored_by_plague_bearer`, `is_area_damage`,
  `poisons_you_inflict_can_stack_infintely` (SkillStatMap: sets skillFlag `necroticPoison`).

### Model (CalcTriggers.lua L1031-1075, CalcOffence.lua L192-198, L4481-4526, L3355-3368)
- Comment: "Assume full releases against a single target sustained by one skill at a time."
- Storage per second = the single highest `PoisonDPSUnmitigated` among your other hit skills x
  PlagueBearerStorageRate / 100. Charge time = cap / storage. Nova releases per second =
  min(use rate, 1 / charge time).
- Nova hit: `skillData.unscalableDamage = true`; PhysicalMin = PhysicalMax = cap. `calcDamage`
  returns the skill's own range "before enemy mitigation"; the damage multiplier (incl. crit
  multiplier) is skipped; enemy resistances, armour and damage taken still apply.
- Area: AreaOfEffect MORE = 6 x 100 = +600% (full store assumed).
- The nova's poison is computed by the normal poison path from the stored hit (not flagged
  unscalable): Poison magnitude and duration modifiers apply to it.
- Misc.lua: `PoisonHitDamagePercentPerMinute` 1200 (20%/s), `BasePoisonDuration` 4.
- Changelog 0.27.0 (2026/12/20): "Add and improve skill support ... Plague Bearer".
- Spec TestTriggers_spec.lua L54-98: "charges Plague Bearer from only the strongest poison source and
  releases a fixed physical hit"; expects storage = max(gas, regular) x 0.08 at 20 quality,
  PhysicalStoredHitMin = capacity, and that "100% more Damage" and huge added damage do not change
  the stored hit; enemy armour 100000 lowers PhysicalHitAverage below capacity.

### Headless run (PoB at fe64d19, full clone, LuaJIT; Lua dialect extensions rewritten to plain Lua)
Setup as the spec: Warmonger Bow; Plague Bearer 20/20; Gas Arrow 20/0 and Poisonburst Arrow 20/0
on their poison stat sets; default enemy. Output:
- Gas Arrow PoisonDPSUnmitigated 114.45; Poisonburst Arrow 52.80.
- Nova: PlagueBearerStorage 9.156/s (= 114.45 x 8%); PlagueBearerStored 22886; charge time 2499.56 s;
  PhysicalStoredHitAvg 22886; PhysicalHitAverage (after default enemy mitigation) 22107.14;
  CritChance 0; AreaOfEffectRadius 47 (4.7 m); PoisonChance 100; NecroticPoison true;
  PoisonDuration 4; PoisonDPS 7.3248 (= poison damage per release x releases per second).
- + "100% increased Magnitude of Poison you inflict": storage 18.312/s, nova PoisonDPS 29.2992
  (x4: x2 faster refill, x2 magnitude on the nova's own Necrotic Poison).
- + "100% increased Poison Duration": storage unchanged 9.156; nova PoisonDuration 8; PoisonDPS 14.6496.
- + "100% more Damage" and "+100% to Critical Damage Bonus": stored hit unchanged 22886;
  storage 19.19/s (the source's poison rose); nova poison per release unchanged.

### Hand calculation (L20, 20 quality, full store)
- Hit = 22886 Physical, pre-mitigation (PoB 22886).
- Necrotic Poison = 20% x 22886 = 4577.2 per second for 4 s = 18308.8 per release.
  PoB: PoisonDPS / Speed = 7.3248 / 0.00040007 = 18308.8. Match.
- Radius 1.8 m x sqrt(1 + 6) = 4.76 m; PoB shows 4.7 (rounds down to 0.1 m).
- Fill: 8% of 114.45 = 9.156/s; 22886 / 9.156 = 2499.6 s. Match.

## Capture notes

Run used a full clone of the pinned commit in /tmp (not the sparse vendor copy) with compound
assignment, `?.`, `continue`, `const` and one lambda rewritten to plain Lua so stock LuaJIT 2.1
can load it; no calculation code was changed. Script: Plague Bearer group, poison sources, read
`build.calcsTab.mainOutput`. PoB's model is its own reading of the gem; it is not game data.
