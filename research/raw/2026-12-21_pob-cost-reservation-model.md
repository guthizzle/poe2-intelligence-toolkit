---
id: R-0072
title: PoB 0.27.0 source, how it computes costs, reservation, leech and recoup
summary: PoB's order of operations for skill costs (support multiplier, increased, more, efficiency) and Spirit reservation.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Modules/CalcOffence.lua, src/Modules/Data.lua, src/Modules/CalcDefence.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate resources and costs mechanics (thread session)
---

## Capture

Fetched from raw.githubusercontent.com at the pinned commit (the harness's
sparse checkout holds only `src/Data`). Code paraphrased line by line.

### Skill costs (CalcOffence.lua 2396-2560, "Calculate costs (may be slightly off due to rounding differences)")

1. `mult = floor(More("SupportManaMultiplier"), 4)`: support cost multipliers
   are multiplied together first and rounded down to 4 digits (comment:
   "Support cost multipliers are calculated first and rounded down after 4 digits").
2. Base cost = the gem level's cost for that resource, plus flat
   `<Resource>CostBase` (e.g. "cost an additional x% of max Mana", Archmage)
   added before the multiplier. Then `finalBaseCost = floor(baseCost * mult + baseCostNoMult)`.
3. Life cost conversion: "Mana Costs Converted to Life Costs" (Blood Magic,
   Lifetap) moves the mana cost into life cost (HybridManaAndLifeCost_Life, capped at 100%).
4. Then, in this order, each step rounding (down when it raises, up when it lowers):
   `× (1 + increased/reduced <Resource>Cost and Cost)` →
   `× more/less <Resource>Cost` → `× more/less Cost` →
   `÷ CostEfficiency` (calcLib.mod of `<Resource>CostEfficiency` and `CostEfficiency`, i.e. 1 + increased efficiency) →
   round to a whole number for upfront flat costs (comment: "The game stores
   upfront resource costs as whole numbers after efficiency") → `+ totalCost`
   (flat "+N to cost" mods).
5. Soul costs are flagged `unaffectedByGenericCostMults`.

### Spirit reservation (CalcOffence.lua 1713-1718)

`SpiritReservedMod = mod(SpiritReserved, Reserved) × floor(mod(ReservationMultiplier), 4) ÷ max(0, mod(SpiritReservationEfficiency, ReservationEfficiency))`.
Only the Spirit pool is reserved by skills in this code path.

### Constants (Data.lua data.misc)

- `LowPoolThreshold = 0.35`
- `ManaRegenBase` = character_inherent_mana_regeneration_rate_per_minute_% / 60 / 100 (= 4% of max mana per second)
- `EnergyShieldRechargeBase` = energy_shield_recharge_rate_per_minute_% / 60 / 100 (= 12.5% per second); `EnergyShieldRechargeDelay = 4`
- `LeechBaseDuration = 1` (seconds); `LeechDmgCap` = EffectiveMaxDamageForLeech (40000)
- Leech duration = LeechBaseDuration ÷ (leech rate modifier) (CalcOffence 4838-4839).

### Recoup (CalcDefence.lua 3448)

`recoupTime = 4 if the "4 Second (resource) Recoup" flag is set, else 8`.

### Spirit base (CalcSetup.lua 975)

`Spirit BASE 0 "Base"`; item `spiritValue` (sceptres etc.) adds BASE Spirit unless `CannotGainSpiritFromEquipment`.

## Capture notes

- This is PoB's model. Where it orders or rounds differently from the game,
  the game wins; nothing here has been checked in game.
- "may be slightly off due to rounding differences" is PoB's own comment.
