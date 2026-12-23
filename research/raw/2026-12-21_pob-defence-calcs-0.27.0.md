---
id: R-0054
title: PoB 0.27.0 defence and EHP calculation code (CalcDefence, Data, Misc, CalcSetup, ConfigOptions)
summary: PoB 0.27.0 code for armour, evasion, deflect, block, resists, ES, MoM, damage order, recharge, recoup and EHP.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Modules/CalcDefence.lua (+ Modules/Data.lua, Data/Misc.lua, Modules/CalcSetup.lua, Modules/ConfigOptions.lua, Modules/CalcOffence.lua)
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate defences and EHP mechanics (thread session)
---

## Capture

Files read at the pinned commit `fe64d19f40608af7595d4a737441c7651aa33e2f`
(PoB PoE2 0.27.0) from raw.githubusercontent.com (Modules/ are not in the
sparse checkout). Line numbers are for that commit. Code is quoted as-is;
`--` comments are PoB's own.

### Constants (Data/Misc.lua, "From Metadata/Characters/Character.ot" and GameConstants.dat)

- Player: `energy_shield_recharge_rate_per_minute_% = 750`,
  `base_maximum_all_resistances_% = 75`, `maximum_physical_damage_reduction_% = 90`,
  `object_inherent_base_maximum_block_%_from_ot = 50`, `base_evasion_rating = 7`,
  `life_per_level = 12`, `mana_per_level = 4`, `base_block_angle_degrees = 210`,
  `character_inherent_mana_regeneration_rate_per_minute_% = 240`.
- Monster: `maximum_physical_damage_reduction_% = 75`,
  `base_maximum_all_resistances_% = 75`, `base_critical_hit_damage_bonus = 30`,
  `base_block_angle_degrees = 180`.
- Game constants: `DefaultMaxEvadeChancePercent = 95`,
  `BasePercentDamageDeflected = 40`, `EffectiveMaxDamageForLeech = 40000`,
  `BasePlayerBrokenArmourDurationMs = 4000`, `BaseBrokenArmourDurationMs = 15000`,
  `SunderedArmourIncreasedPhysicalDamageTaken = 25`.

### Magic numbers (Modules/Data.lua `data.misc`, lines 247-327)

```
DamageReductionCap = data.characterConstants["maximum_physical_damage_reduction_%"],
ResistFloor = -200,
MaxResistCap = 90,
EvadeChanceCap = data.gameConstants["DefaultMaxEvadeChancePercent"],
DeflectionChanceCap = 95, -- maybe a gameConstant?
BlockChanceCap = 90,
DeflectEffect = data.gameConstants["BasePercentDamageDeflected"],
AvoidChanceCap = 75,
ArmourRatio = 10,
LowPoolThreshold = 0.35,
EnergyShieldRechargeBase = data.characterConstants["energy_shield_recharge_rate_per_minute_%"] / 60 / 100,
EnergyShieldRechargeDelay = 4,
LeechDmgCap = data.gameConstants["EffectiveMaxDamageForLeech"],
-- Expected values to calculate EHP
normalEnemyDPSMult = 1 / 4.40,
stdBossDPSMult = 4 / 4.40,
pinnacleBossDPSMult = 8 / 4.40,
pinnacleBossPen = 15 / 5,
uberBossDPSMult = 10 / 4.25,
uberBossPen = 40 / 5,
ehpCalcMaxIterationsToCalc = 50,
```

### Hit, evade, deflect and armour functions (CalcDefence.lua 33-71)

```
function calcs.monsterHitChance(evasion, accuracy)
	local rawChance = ( 1 - ( 0.95 * evasion ) / ( evasion + 4 * accuracy ) ) * 100
	return m_max(m_min(round(rawChance), 100), 5)
function calcs.deflectChance(deflection, accuracy)
	if deflection < 1 then return 0 end
	local chanceToNotDeflect = accuracy / ( accuracy + deflection * 0.12 ) * 150 - 50
	return m_max(m_min(100 - round(chanceToNotDeflect), data.misc.DeflectionChanceCap), 0)
function calcs.armourReductionF(armour, raw)
	elseif armour < 0 then -- account for Armour break below zero
		return -((armour / (armour + raw * data.misc.ArmourRatio) * 100))
	return (armour / (armour + raw * data.misc.ArmourRatio) * 100)
```

Evade (1508-1528): `EvadeChance = 100 - (monsterHitChance(Evasion, enemyAccuracy) - EvadeChance mods) * enemy HitChance mod`,
capped at `EvadeChanceMax or EvadeChanceCap`; `UnluckyEvade` squares it
(`EvadeChance * EvadeChance / 100`). Separate Melee/Projectile/Spell/
SpellProjectile evasion values exist. `CannotEvade` or enemy `CannotBeEvaded` -> 0.
Enemy accuracy = `monsterAccuracyTable[enemyLevel]` (CalcSetup 1036).

Deflect (1567-1573): `DeflectionRating = BASE DeflectionRating + (Evasion *
EvasionGainAsDeflection% + Armour * ArmourGainAsDeflection%) * inc/more DeflectionRating`;
`DeflectIsLucky` -> `1 - (1-chance)^2`; `DeflectEffect = min(max(40 + BASE DeflectEffect, 0), 100)`.

### Resistances (CalcDefence.lua 935-990; CalcSetup.lua 27-36, 982-989)

- Base max for Fire/Cold/Lightning/Chaos: 75 ("Base"). Max = `min(MaxResistCap 90, sum of ResistMax mods)`; floor -200.
- `-- Fractional resistances are truncated` (`m_modf`).
- Final = `max(min(total, max), min)`; outputs `ResistOverCap`, `Missing<type>Resist`.
- Base resist mods: Fire/Cold/Lightning `env.configInput.resistancePenalty or -60`, Chaos 0.
  ConfigOptions.lua 43: `resistancePenalty` list `Act 1 (0%)`, `Act 2 (-10%)` ...
  `Act 6 (-50%)`, `Endgame (-60%)`, `defaultIndex = 7` (Endgame).
- Resistance conversion mods (`<From>ResConvertTo<To>`, `<From>MaxResConvertTo<To>`) and
  "Melding of the Flesh" (all elemental max = highest) are handled here.

### Block (CalcDefence.lua 1007-1105)

- `BlockChanceMax = min(BaseBlockChanceMax 50 + BlockChanceMax mods, BlockChanceCap 90)`
  (or Override). Base block = shield `armourData.BlockChance` in Weapon 2/3.
- `BlockChance = min(round((base + BASE BlockChance) * (1 + inc/100) * more), BlockChanceMax)`.
- Spell block (legacy PoE1 fields) and projectile block also computed;
  `CannotBlockAttacks`/enemy `CannotBeBlocked` -> 0.
- Lucky/unlucky block; `EHPUnluckyWorstOf` config halves luck per step.
- `BlockEffect = 100 - BASE BlockEffect` (damage taken on block = 100 - BlockEffect).

### Primary defences (1406-1478)

- Armour, Evasion, ES from item slots (Helmet, Gloves, Boots, Body Armour,
  Weapon 2, Weapon 3) and global BASE, each scaled by its own inc/more and
  "Defences". `Unbreakable` doubles body armour Armour; with `IronReflexes`
  also doubles body Evasion. Conversions between Armour/Evasion/ES/Life/Mana/Ward
  are capped at 100% total.
- `CannotHaveES` -> ES 0. `ArmourESRecoveryCap` / `EvasionESRecoveryCap`
  cap ES recovery at Armour / Evasion (Scarred Faith-style).

### Damage reduction (1878-1893)

```
output.DamageReductionMax = modDB:Max(nil, "DamageReductionMax") or data.misc.DamageReductionCap
modDB:NewMod("ArmourAppliesToPhysicalDamageTaken", "BASE", 100)
```
Per type: `<type>DamageReductionMax` (default 90); flat `<type>DamageReduction`
plus `...WhenHit`. Armour applies to other types only via
`ArmourAppliesTo<type>DamageTaken` (and `...ToElementalDamageTaken`).
Hit mitigation (429-442): `totalDR = min(max, armourDR + flatDR)`,
minus enemy Overwhelm, times `ResistTakenHitMulti`.

### Energy shield recharge and recoup (1772-1872, 776-790)

```
local recharge = output.EnergyShield * data.misc.EnergyShieldRechargeBase * (1 + inc/100) * more
local rechargeBase = modDB:Override(nil, "EnergyShieldRechargeBase") or (data.misc.EnergyShieldRechargeDelay + modDB:Sum("BASE", nil, "EnergyShieldRechargeFaster"))
output.EnergyShieldRechargeDelay = rechargeBase / (1 + modDB:Sum("INC", nil, "EnergyShieldRechargeFaster") / 100)
```
`EnergyShieldRechargeAppliesToLife` (Eternal Youth) recharges Life at the same rate
times Life recovery rate mod. `NoEnergyShieldRecharge`/`CannotGainEnergyShield` stop it.
Recoup: shown "over 8 seconds", or 4 with a `4SecondRecoup` flag. Pseudo-recoup
("% of physical damage prevented ... recouped") defaults to 4 seconds.

### Order damage is taken in (calcs.reducePoolsByDamage, 475-706)

Per hit, by damage type: allies that take damage before you (Frost Shield,
spectres, totems, companion, Soul Link) -> Aegis (typed, shared elemental,
shared) -> Guard (typed, shared, at their absorb rate) -> then, iterating types
in reverse (Chaos, Fire, Cold, Lightning, Physical):

```
local esDamageTypeMultiplier = damageType == "Chaos" and not modDB:Flag(nil, "ChaosNotDoubleESDamage") and 2 or 1
local esBypass = output[damageType.."EnergyShieldBypass"] / 100 or 0
local MoMEffect = m_min(output.sharedMindOverMatter + output[damageType.."MindOverMatter"], 100) / 100
local MoMPool = MoMEffect < 1 and m_min(lifeHitPool / (1 - MoMEffect) - lifeHitPool, mana) or mana
```
1. Energy shield takes `damage * (1 - esBypass)`, chaos removing twice as much ES.
2. Mind Over Matter: `MoMEffect` share of the rest comes from unreserved mana,
   limited so mana and life run out together when MoMEffect < 1.
3. Life loss prevention (e.g. Petrified Blood) if any; then Life down to 1,
   then Runic Ward (if not bypassed), then remaining Life.
EnergyShieldBypass is 100 for a type when it cannot hit ES (2901), else the sum
of bypass mods, clamped 0-100. ManaUnreserved is the MoM pool;
`LifeRecoverable` (unreserved life, or 35% with the Low Life config) is the life pool.
`DamageTakenFromManaBeforeLife` is summed and capped at 100 (2917).

### Self-hit handling (CalcOffence.lua 109-155)

`selfHitHandlers` for "Heartbound Loop", "Trauma" (Physical) and
"Sacrificial Flame" (Fire) call `calcs.applyDmgTakenConversion`, which for the
self-hit applies damage-taken-as shifts, increased/more damage taken, flat
damage reduction, `ArmourAppliesTo<type>DamageTaken` (100% for Physical by the
global mod above) and resistance, unless the skill has
`SelfIgnore<type>Resistance` / `SelfIgnoreBase<type>DamageReduction`.
The code comment: `-- applyDmgTakenConversion does NOT consider the "And protect me from Harm" yet`.
It does not roll evade, deflect or block and does not run the pool order above.

### EHP (buildDefenceEstimations, 2192-3420; ConfigOptions.lua 135, 1983-2140, 2271)

- Enemy damage per type from config or placeholder. `enemyIsBoss` list
  None / Boss / Pinnacle / Uber, `defaultIndex = 3` (Guardian/Pinnacle Boss).
  Placeholder damage per type = `round(monsterDamageTable[level] * 1.5 * DPSMult)`,
  level = config enemy level (Pinnacle/Uber: at least 82); chaos placeholder is
  damage / 2.5 for None/Boss. Pinnacle: elemental pen placeholder `pinnacleBossPen` (3),
  ele resist placeholder 50; Uber: `uberBossPen` (8), DamageTaken MORE -70 on the boss.
  Enemy crit chance placeholder 5, crit damage = monster base 30.
- `enemyDamageType` config: Average (default), Untyped, Damage Over Time, or one type
  (Melee, Projectile, Spell, SpellProjectile). Average uses the mean of the four
  not-hit chances.
- `NumberOfDamagingHits` = hits of the (mitigated) enemy hit needed to empty the pools
  (iterative, max 50 iterations, speed-up x8).
- Mitigated per-hit damage = TakenHit x `(1 - BlockChance * BlockEffect/100)` x
  suppression x `(1 - DeflectChance * DeflectEffect / 10000)` x `(1 - AvoidChance)`;
  gain on block (life/mana/ES/ward on block) is added per hit unless
  `DisableEHPGainOnBlock`.
- `TotalNumberOfHits = NumberOfMitigatedDamagingHits / (1 - ConfiguredNotHitChance / 100)`,
  where not-hit chance combines evade, dodge and "avoid all damage from hits".
- `output["TotalEHP"] = output["TotalNumberOfHits"] * output["totalEnemyDamageIn"]`
  (totalEnemyDamageIn is the raw enemy damage summed over types).
- `EHPUnluckyWorstOf` (Average / Unlucky / Very Unlucky) squares block, evade,
  avoid chances once or twice. Maximum hit taken per type is computed separately
  (`<type>MaximumHitTaken`, `SecondMinimalMaximumHitTaken`).

## Capture notes

- This is PoB's model, not game code. Where PoB says so itself ("Approximate
  evade chance", "maybe a gameConstant?" on the 95% deflect cap) it is flagged
  in the sorted note.
- Spell block, spell suppression, dodge and spell dodge are PoE1-era fields
  still present in the code; no 1.0 game text found for them (sorted note gaps).
- The `Act N` resistance-penalty steps are PoB's config labels; 1.0's real
  per-act penalty is not in this capture.
