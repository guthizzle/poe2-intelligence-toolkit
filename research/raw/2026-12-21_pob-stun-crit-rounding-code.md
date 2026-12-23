---
id: R-0242
title: PoB 0.27 code for cold and heavy stun, crit accuracy re-roll, more rounding, added damage, light stun
summary: PoB turns cold heavy stun off on every build; attack crit x hit chance; more products rounded to 0.01.
source_type: pob-data
source_url: pob:fe64d19:src/Modules/CalcSetup.lua, src/Modules/CalcOffence.lua, src/Modules/CalcDefence.lua, src/Classes/ModDB.lua, src/Modules/Data.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: sweep agent (hit maths, stun, crit), thread session
---

## Capture

**Cold and heavy stun.**
- `src/Modules/Data.lua:436-460`: `data.buildupTypes.HeavyStun.ScalesFrom` lists Physical, Fire, Cold, Lightning, Chaos.
- `src/Modules/CalcSetup.lua:101`: `modDB:NewMod("ColdCannotHeavyStun", "FLAG", true)` (added to every player's base mods, no condition).
- `src/Modules/CalcOffence.lua:5482-5499` `canDoAilment`: a listed type returns false when `skillModList:Flag(cfg, damageType.."Cannot"..ailmentType)` is set, so the Cold entry is switched off by `ColdCannotHeavyStun`. `skillModList` has the actor's modDB as parent (`CalcActiveSkill.lua:534`).
- Buildup (`CalcOffence.lua:6072-6077`): `enemyPoiseThreshold = floor(monsterPoiseThresholdTable[level] x mod(PoiseThreshold, <ailment>Threshold, EnemyStunThreshold for HeavyStun, EnemyAilmentThreshold for Freeze/Electrocute))`; `buildup% per hit = <Ailment>DamageScale / threshold x (1 + inc/100) x more x 100`.

**Light stun.** `src/Data/Misc.lua:46-49` holds LightStunMinimumChance 15, LightStunRatioScale 58, LightStunMinimumChancePlayer 15, LightStunRatioScalePlayer 44. The only light stun maths is the player's own chance to be stunned, `CalcDefence.lua:2805-2813`: `effectiveEnemyDamage = totalTakenHit + PhysicalTakenHit x 0.25` (times monster physical/melee multipliers), `baseStunChance = min(StunBaseMult x effectiveEnemyDamage / StunThreshold, 100)` with `StunBaseMult = 200` hard-coded (`Data.lua:295`) and `MinStunChanceNeeded = LightStunMinimumChancePlayer`. LightStunRatioScale is not referenced anywhere in src/Modules. PoB computes no light stun chance for the player's hits on enemies.

**Crit accuracy re-roll.** `CalcOffence.lua:4131-4143`:
"-- The game uses an integer permyriad chance for each critical strike roll." then, in effective mode, "-- Hits that make an accuracy check make a second accuracy check if they roll a crit. If that fails, the crit is nullified and it just stays a normal hit" with the link `https://www.pathofexile.com/forum/view-thread/11707/filter-account-type/staff/page/10#p748465` and `output.CritChance = output.CritChance * output.AccuracyHitChance / 100`. Lucky crit is applied after this.

**More rounding.** `src/Classes/ModDB.lua:214-252` `MoreInternal`: multiplies `(1 + value/100)` for every matching MORE mod in one store, then `result = result * round(modResult, 2)` unless the stat is in `data.highPrecisionMods` (then floored to that precision); a parent store's product is multiplied on separately.

**Added damage.** `CalcOffence.lua:4405-4413`: `addedMult = calcLib.mod(skillModList, cfg, "Added"..type.."Damage", "AddedDamage")`; `base = (skill base + bonus + added x addedMult) x baseMultiplier`. `AddedDamage` MORE comes only from stats `added_damage_+%_final` and `active_skill_added_damage_+%_final` (`SkillStatMap.lua:1191-1196`); no skill in `src/Data/Skills/*.lua` carries either stat. Gem base damage per level = `SkillDamageBaseEffectiveness (3.885209) x baseEffectiveness x (1 + incrementalEffectiveness x (level-1)) x (1 + damageIncrementalEffectiveness)^(level-1)` (`CalcTools.lua:188-193`).

## Capture notes

Read only the matching blocks. The crit re-roll source is a 2013 PoE1 staff
post (Mark_GGG era mechanics thread); PoB has no PoE2 source for it. The
library's earlier note that "PoB lets cold build heavy stun" read only the
buildupTypes table and missed the CalcSetup flag.
