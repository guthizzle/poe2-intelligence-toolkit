---
id: R-0060
title: PoB 0.27.0 calc source and game constants for hit damage, mitigation and ailments
summary: PoB 0.27.0 formulas for inc/more, conversion, crit, resist/pen/exposure, DoT, ailments, buildup; game constants.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Modules/CalcOffence.lua, CalcPerform.lua, CalcTools.lua, CalcSetup.lua, CalcDefence.lua, Data.lua, Classes/ModDB.lua, Data/Misc.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate core damage maths and ailments (thread session)
---

## Capture

PoB (PoE2) 0.27.0, commit `fe64d19f40608af7595d4a737441c7651aa33e2f` (the
pin in `vendor/pob-poe2.lock`). Line numbers are for that commit. Code is
quoted as-is (Lua), trimmed to the relevant lines; `...` marks cuts.

### 1. Increased and more (Classes/ModDB.lua, Modules/CalcTools.lua)

- `ModDBClass:SumInternal` (l.137): every matching mod of the type is added:
  `result = result + mod.value` (also through the parent store).
- `ModDBClass:MoreInternal` (l.214): every matching MORE mod multiplies:
  `modResult = modResult * (1 + value / 100)`, then
  `result = result * round(modResult, 2)` unless the stat is in
  `data.highPrecisionMods` (CritChance BASE has precision 2); parent store
  results multiply in.
- `calcLib.mods` (CalcTools l.26): `return 1 + modStore:Sum("INC", cfg, ...) / 100, modStore:More(cfg, ...)`;
  `calcLib.mod` returns `inc * more`.

### 2. Base, added, conversion, gain (CalcOffence.lua)

- Base hit (l.4404-4415):
  `addedMult = calcLib.mod(skillModList, cfg, "Added"..damageType.."Damage", "AddedDamage")`;
  `baseMin = ((source[damageTypeMin] or 0) + (source[damageType.."BonusMin"] or 0) + (addedMin * addedMult)) * baseMultiplier`
  where `baseMultiplier = grantedEffectLevel.baseMultiplier or skillData.baseMultiplier or 1`
  (e.g. an attack gem level row `{ baseMultiplier = 0.6, ... }`, Data/Skills/act_str.lua l.169).
  `source` is the weapon for attacks, the skill for spells.
- Conversion order list (l.35): `local dmgTypeList = {"Physical", "Lightning", "Cold", "Fire", "Chaos"}`
  "ordered according to the conversion sequence".
- `processDamageConversion` (l.74): skill conversion sums
  `SkillDamageConvertTo<To>`, `Skill<From>DamageConvertTo<To>`; other
  conversion sums `DamageConvertTo<To>`, `<From>DamageConvertTo<To>`,
  `ElementalDamageConvertTo<To>` (elemental sources), `NonChaosDamageConvertTo<To>`.
  "Scale if over 100%": `if total > 100 then local factor = 100 / total ...`.
- Conversion table (l.2653-2733): "First step: Process skill conversion",
  "Second step: Process global conversion and gains" applied to the unconverted
  part and to the skill-converted part; "The game stores each final
  conversion destination as a whole percent": `local conversion = round(amount * 100)`.
- Summed base per type (l.4446-4455):
  `summedMin = baseMin * convMult + convertedMin + gainedMin`. Gained damage
  (`calcGainedDamage`, l.173) is taken from `(baseMin + convertedMin) * gainMult`
  of the source type, i.e. from base values before increased/more.
- Type modifiers (l.193-246, l.4477): `calcDamage(..., damageType, 0)` with
  `typeFlags = bor(typeFlags, dmgTypeFlags.flags[damageType])`;
  mod names are `"Damage"` plus `<Type>Damage` for every flag set, and
  `ElementalDamage` for Fire/Cold/Lightning (flags table l.36-45:
  `Elemental = 0x0E`). Result:
  `round(summedMin * inc * more * moreMinDamage + addMin)` with
  `inc = 1 + skillModList:Sum("INC", cfg, unpack(modNames)) / 100`,
  `more = skillModList:More(cfg, unpack(modNames))`.
  The call passes typeFlags 0, so only the final type's modifiers apply.

### 3. Crit, lucky, double damage (CalcOffence.lua)

- l.4131: "The game uses an integer permyriad chance for each critical strike roll."
  `output.CritChance = round(((baseCrit + base) * (1 + inc / 100) * more + enemyCritChance) * 100) / 100`
  where `baseCrit` is the weapon's or skill's base, `base` is summed BASE
  `CritChance` mods, `enemyCritChance` is `enemyDB:Sum("BASE", nil, "SelfCritChance")`.
- l.4134: capped by `CritChanceCap`; CalcSetup l.104: `modDB:NewMod("CritChanceCap", "BASE", 100, "Base")`.
- l.4140-4144: "Hits that make an accuracy check make a second accuracy check
  if they roll a crit. If that fails, the crit is nullified" citing a
  pathofexile.com forum thread (PoE1 staff post):
  `output.CritChance = output.CritChance * output.AccuracyHitChance / 100`.
- l.4146: CritChanceLucky: `(1 - (1 - c/100) ^ 2) * 100`.
- Crit bonus (l.4236-4245): `extraDamage = Sum("BASE", "CritMultiplier")/100 * (1 + Sum("INC","CritMultiplier")/100) * More("CritMultiplier")`;
  `PreEffectiveCritMultiplier = 1 + extraDamage`. CalcSetup l.980 adds
  BASE `data.characterConstants["base_critical_hit_damage_bonus"]`.
- Hit pass (l.4469-4527): pass 1 crit, pass 2 non-crit; crit pass multiplies
  by `output.CritMultiplier`; `allMult` includes `ScaledDamageEffect`
  (double/triple damage). Lucky hit average: `min / 3 + 2 * max / 3`.
- Double/triple damage (l.4297-4316): chances capped at 100; "Triple Damage
  overrides Double Damage"; `DoubleDamageEffect = chance/100`,
  `TripleDamageEffect = 2 * chance / 100`.
- "Store pre-resist/armour/penetration hit damage for ailment calculations"
  (l.4540): `StoredHitMin/Max/Avg`, `StoredCritMin/Max/Avg` are taken after
  crit and `allMult` but before enemy mitigation.

### 4. Enemy mitigation on hits (CalcOffence.lua, CalcDefence.lua, Data.lua)

- `calcPenResist` (l.487): `return resist > minPen and m_max(resist - pen, minPen) or resist`;
  `minPen` defaults to 0 (l.4557); mod "your hits can penetrate elemental
  resistances down to a minimum of -X%" sets `ElementalPenetrationMinimum` (ModParser l.3791).
- `calcResistForType` (l.845-858): enemy resist clamped to
  `[data.misc.ResistFloor, maxResist]`; `ResistFloor = -200`, `MaxResistCap = 90`,
  `EnemyMaxResist = monsterConstants["base_maximum_all_resistances_%"]` = 75.
- Hit multiplier (l.4639-4660): `effMult = (1 + takenInc / 100) * takenMore`, then
  `effMult = effMult * (1 - effectiveResist / 100)`; `takenInc` sums enemy
  `DamageTaken`, `<Type>DamageTaken`, `ElementalDamageTaken` (elemental),
  `ProjectileDamageTaken` etc. Penetration is only read in this hit path.
- Physical (l.4562-4590): armour reduction
  `calcs.armourReductionF(armour, raw) = armour / (armour + raw * data.misc.ArmourRatio) * 100`
  (CalcDefence l.57), `ArmourRatio = 10`; negative armour (armour break below
  zero) gives a negative reduction; total capped at
  `EnemyPhysicalDamageReductionCap = monsterConstants["maximum_physical_damage_reduction_%"]` = 75
  (players: characterConstants 90), floor `-NegArmourDmgBonusCap` = -100.
- Exposure (CalcPerform l.3754-3783): per element, the largest
  `floor((value + ExtraExposure) * (1 + exposure effect/100) * ExposureEffectOnSelf)`
  is applied as `enemyDB:NewMod(element.."Resist", "BASE", -magnitude, source)`.
  The config option applies 20 (ConfigOptions l.1886-1892:
  `enemyModList:NewMod("FireExposure", "BASE", 20, "Config", ...)`).
  Support gem Fire Exposure (sup_str.lua l.3945): "Supports any Skill that
  Hits, causing it to inflict Exposure when it inflicts Ignite",
  `inflict_exposure_for_x_ms_on_ignite = 8000`.

### 5. Skill damage over time (CalcOffence.lua l.6558-6650)

- `dotCfg.flags = bor(ModFlag.Dot, skillCfg.flags)` with Hit, Area, Spell,
  Attack, Projectile flags removed unless the skill says the DoT counts as them.
- `effMult = (1 - resist / 100) * (1 + takenInc / 100) * takenMore`; for
  Physical `resist = m_max(0, m_min(enemyDB:Sum("BASE", nil, "PhysicalDamageReduction"), cap))`
  (no armour); no penetration term.
- `total = baseVal * (1 + inc/100) * more * (1 + mult/100) * (aura or 1) * effMult`
  with `inc`/`more` over `Damage`, `<Type>Damage`, `ElementalDamage` and
  `mult` = `DotMultiplier` + `<Type>DotMultiplier` BASE sums.

### 6. Damaging ailments (CalcOffence.lua l.5634-5960)

- `data.misc` (Data.lua l.279-284): `BleedPercentBase = BleedingHitDamagePercentPerMinute / 60 / 100`,
  same for Poison and Ignite; durations from `BaseBleedingDuration`,
  `BasePoisonDuration`, `BaseIgniteDuration`.
- Default damage types (Data.lua `data.defaultAilmentDamageTypes`): Bleed
  scales from Physical, deals Physical; Poison from Physical+Chaos, deals
  Chaos; Ignite from Fire, deals Fire; Shock from Lightning; Chill from Cold.
- Stack limit: `local maxStacks = 1`; necrotic poison `math.huge`; otherwise
  only with `<Ailment>CanStack` (`maxStacks + Sum("BASE", <Ailment>Stacks)`).
- Duration: `durationBase * durationMod / rateMod * debuffDurationMult` with
  `rateMod = (calcLib.mod(..., ailment.."Faster") + enemy Self<Ailment>Faster/100) / calcLib.mod(..., ailment.."Slower")`.
- Source damage: `calcMinMaxUnmitigatedAilmentSourceDamage` uses
  `StoredHitMin/Max` and `StoredCritMin/Max` (pre-mitigation, crit included)
  of the types that can inflict it, times `More(<Type><Ailment>Buildup)`.
- Roll: "shift damage towards top of range as only top applications apply":
  `ailmentRollAverage = (ailmentStacks - (maxStacks - 1)/2) / (ailmentStacks + 1) * 100`
  when more applications than the limit, else 50.
- Magnitude: `MagnitudeEffect = calcLib.mod(skillModList, dotCfg, "AilmentMagnitude")`;
  `ailmentPercentBase = data.misc[ailment.."PercentBase"] * MagnitudeEffect`;
  `unmitigatedDPS = baseVal * effectMod * rateMod * activeAilments`
  (`effectMod = calcLib.mod(..., "AilmentEffect")`); then
  `* effMult` with `effMult = (1 - resist / 100) * (1 + takenInc / 100) * takenMore`
  (takenInc includes `DamageTakenOverTime`). No generic Damage INC/MORE term.
- Ailment crit share: `ailmentCritChance = 100 * (1 - (1 - CritChance/100) ^ max(StackPotential, 1))`.
- ModParser l.824-835: "magnitude of bleeding/ignite/poison" -> `AilmentMagnitude`
  with the ailment keyword; "effect of poison you inflict" -> `AilmentEffect`.
- Bleed/Poison chance (l.6032-6050): flat chance,
  `m_min(100, base * (1 + inc / 100) * more)` over `<Ailment>Chance`, `AilmentChance`.

### 7. Threshold ailments (CalcOffence.lua l.5447-6320, Data.lua, Data/Misc.lua)

- Enemy threshold: `data.monsterAilmentThresholdTable[env.enemyLevel] * calcLib.mod(enemyDB, nil, "EnemyAilmentThreshold")`;
  table from Misc.lua l.13 (level 1: 15 ... level 83: 74191).
- Ignite/Shock chance (l.6116-6150): "Flammability uses damage before
  mitigation, but shock chance uses damage after it";
  `chance = (hitAvg / enemyThreshold * gameConstants[<Ailment>ChanceMultiplier] + base) * (1 + inc / 100) * more`
  (`IgniteChanceMultiplier = 20`, `ShockChanceMultiplier = 25`); ignite adds
  flammability from other hits within `BaseFlammabilityDuration` (8 s).
- Chill (l.6052-6063): applies if unmitigated cold damage
  `> enemyThreshold / gameConstants.ChillEffectMultiplier`; effect
  `ChillEffectMultiplier * (damage / enemyThreshold) * effectMod` (l.6186);
  `data.nonDamagingAilment.Chill = { default = 30, min = 30, max = ChillMaxEffect (50), duration = BaseChillDuration }`.
- Shock: `data.nonDamagingAilment.Shock = { default = BaseShockMagnitude (20), min = 20, max = 100 }`;
  CalcSetup l.82 `ShockBase` = 20; CalcPerform l.3564-3580 applies it as
  `DamageTaken INC num` on a Shocked enemy, after `EnemyShockMagnitude`/`AilmentMagnitude`
  scaling, capped by `ShockMax`. The breakdown table in CalcOffence l.6192
  still uses `50 * ((damage / enemyThreshold) ^ 0.4) * effectMod` (display only).
- Buildup (l.6070-6112), for Freeze, Electrocute, HeavyStun, Pin:
  `poiseBuildup = gameConstants[<x>DamageScale] / enemyPoiseThreshold * (1 + inc / 100) * more * 100`
  per point of hit damage, enemy threshold from `data.monsterPoiseThresholdTable`
  (Misc.lua l.14, level 1: 30). Damage types (`data.buildupTypes`): Freeze
  from Cold; HeavyStun from all five; Electrocute and Pin from none by default.
  Min/max use mitigated damage (`* effMulti`); the average (`hitAvg`) does not.
- Stun duration (l.6330-): base `skillData.baseStunDuration or 0.35` s.

### 8. GameConstants (Data/Misc.lua l.19-140, "From GameConstants.dat")

```
LightStunMinimumChance 15, LightStunRatioScale 58, LightStunMinimumChancePlayer 15, LightStunRatioScalePlayer 44,
HeavyStunDamageScale 0.58, HeavyStunThresholdModifier 500, HeavyStunModifierDuration 16.5,
FreezeDamageScale 2.1, FreezeDamageScalePlayer 2, FreezeDuration 4, FreezeDurationPlayer 2, FreezeThresholdModifier 500, FreezeModifierDuration 14,
ElectrocuteDamageScale 1.7, ElectrocuteDuration 5000, ElectrocuteDurationPlayer 2000, ElectrocuteThresholdModifier 500, ElectrocuteModifierDuration 15,
PinDamageScale 4.2, PinDuration 3, PinDurationPlayer 2, PinThresholdModifier 500, PinModifierDuration 13,
ShockChanceMultiplier 25, IgniteChanceMultiplier 20, MiscAilmentChanceMultiplier 25, AilmentChanceExponent 1,
BaseShockMagnitude 20, ChillEffectMultiplier 100, ChillMaxEffect 50, DrenchedShockChanceMultiplier 50, DrenchedFreezeBuildupMultiplier 25,
BleedingHitDamagePercentPerMinute 1800, IgniteHitDamagePercentPerMinute 1200, PoisonHitDamagePercentPerMinute 1200,
BaseBleedingDuration 8, BaseBleedingDurationPlayer 5, BaseChillDuration 8, BaseChillDurationPlayer 2,
BaseShockDuration 8, BaseShockDurationPlayer 4, BasePoisonDuration 4, BaseIgniteDuration 5,
BaseBloodstainedAfterBleedingDuration 6, BloodstainedMultiplierWhenMovingOrBleedingAggravated 2,
ImpalePercentage 0.3, ImpaleMaximumStacks 20, PlayerAilmentThresholdLifeFactor 0.5,
CullingStrikeNormalThreshold 35, Magic 20, Rare 10, Unique 5,
BaseFlammabilityDuration 8, BaseFlammabilityDurationPlayer 4, IgniteNonHitFlammabilityModifier 0.8,
NonHitFlammabilityPermyriadThresholdToIgnite 5000, BasePercentDamageDeflected 40, DefaultMaxEvadeChancePercent 95
```

characterConstants (l.281): `base_maximum_all_resistances_% 75`,
`maximum_physical_damage_reduction_% 90`, `base_critical_hit_damage_bonus 100`,
`unarmed_base_critical_strike_chance 500`. monsterConstants (l.385):
`maximum_physical_damage_reduction_% 75`, `base_maximum_all_resistances_% 75`,
`base_critical_hit_damage_bonus 30`, `stun_base_duration_override_ms 500`,
`base_heavy_stun_duration_ms 2000`, `melee_hit_damage_stun_multiplier_+%_final_from_ot 33`,
`physical_hit_damage_stun_multiplier_+%_final_from_ot 100`.
playerMinionIntrinsicStats: `base_critical_hit_damage_bonus 70`.

## Capture notes

- The constants come from the game client's GameConstants.dat through PoB's
  exporter, so they are game data; the formulas are PoB's model of the game.
- Read with grep on the pinned checkout; `vendor/pob-poe2.lock` now also
  checks out `src/Modules/` and `src/Classes/ModDB.lua`, `ModStore.lua`
  so later sessions can re-read these lines.
- Not captured: defence-side formulas (evasion, block, deflection, ES),
  leech, minion maths, triggers.
