---
id: R-0232
title: PoB 0.27.0 (fe64d19) ailment stack limit, chill threshold/magnitude code and stack-limit stat texts
summary: PoB default stack 1 for all damaging ailments; chill flagged above 1% of threshold; magnitude 100 x dmg/threshold.
source_type: pob-data
source_url: pob:fe64d19:src/Modules/CalcOffence.lua; src/Modules/Data.lua; src/Data/StatDescriptions/stat_descriptions.lua; src/Data/Skills/*.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: sweep agent (ailments and exposure scope)
---

## Capture

### CalcOffence.lua 5713-5726 (damaging ailment stack limit)

```lua
local maxStacks = 1
...
elseif necrotic then ... maxStacks = math.huge
elseif skillModList:Flag(skillCfg, ailment .. "CanStack") then
    maxStacks = skillModList:Override(cfg, ailment .. "Stacks") or ((maxStacks + skillModList:Sum("BASE", cfg, ailment .. "Stacks")) * skillModList:More(cfg, ailment .. "Stacks"))
end
```
Same default (1) for Bleed, Ignite and Poison.

### CalcOffence.lua 6052-6062 (does the hit chill?)

```lua
local chillMinimumThreshold = enemyThreshold / data.gameConstants.ChillEffectMultiplier
if unmitigatedColdDamage > chillMinimumThreshold then
    output["ChillChanceOnHit"] = 100 ...
```
So PoB treats any hit above 1% of the ailment threshold (threshold / 100) as chilling.

### CalcOffence.lua 6184-6187 (chill magnitude)

```lua
effect = function(damage, effectMod) return data.gameConstants.ChillEffectMultiplier * (damage / enemyThreshold) * effectMod end,
thresh = function(damage, value, effectMod) return damage * (data.gameConstants.ChillEffectMultiplier * effectMod / value) end,
```
Damage passed in is `calcAverageUnmitigatedSourceDamage(...)` (cold damage before enemy mitigation). The Shock row in the same table still uses `50 * ((damage / enemyThreshold) ^ 0.4)`.

### Data.lua 431

`["Chill"] = { associatedType = "Cold", alt = false, default = 30, min = 30, max = data.gameConstants["ChillMaxEffect"], ... }`

### stat_descriptions.lua (client stat text carried by PoB)

- `number_of_additional_ignites_allowed`: "You can inflict an additional Ignite on an Enemy" (value 1); "You can inflict {0} additional Ignites on an Enemy" (2+)
- `bleeding_stacks_up_to_x_times`: "You can inflict Bleeding on an Enemy up to {0} times\nYour Bleeding does not deal extra Damage while the Enemy is moving"
- `number_of_additional_poison_stacks`: "Targets can be affected by {0:+d} of your Poisons at the same time"
- `map_base_ground_fire_damage_to_deal_per_10_seconds`: "Area has patches of Ignited Ground"; `map_base_ground_fire_damage_to_deal_per_minute`: "Area has patches of Burning Ground"

### ModCache.lua (parsed 1.0 mod lines)

Poison limit lines present: "Targets can be affected by +1/+2/+3 of your Poisons at the same time", "Double the number of your Poisons that targets can be affected by at the same time". No "additional Ignite" or "inflict Bleeding on an Enemy up to" line exists.

### Skills data (exposure magnitudes carried in skill stats)

- Primal Strikes `all_exposure_on_hit_magnitude` 50; Frost Bomb `active_skill_all_elemental_exposure_magnitude` 30, `..._compounding_magnitude` 2, `..._compounding_magnitude_cap` 50; Candlemaker's Incinerate `incinerate_applies_%_exposure_if_consumed_fire_infusion` 30
- Fire / Lightning / Cold Exposure supports: `inflict_exposure_for_x_ms_on_ignite` 8000 / `..._on_shock` 8000 / `support_apply_exposure_for_X_ms_on_freeze` 8000 (duration only, no magnitude)
- Exposing Cry `all_exposure_on_hit_for_duration_ms` 5000; Potent Exposure `exposure_effect_+%` 30; Subjugation `support_tempered_valour_banner_applies_%_elemental_exposure_per_1000_armour` 2
- Molten Blast quality `inflict_exposure_on_hit_%_chance`; Ruzhan's Zealotry `inflict_exposure_on_hit_%_chance` 100

### Ignited-ground related skill data

- Flamewalker (FlamewalkerPlayer): stats `secondary_minimum_base_fire_damage`, `secondary_maximum_base_fire_damage`, `display_skill_deals_secondary_damage`; skill types include Hit, DamageOverTime, CreatesGroundEffect.
- Flame Breath (WyvernFlameBreathPlayer): `active_skill_base_secondary_area_of_effect_radius` 20 (the 2 m "Immolation radius"), `active_skill_ignite_chance_+%_final` 200, `active_skill_ignite_effect_+%_final` -60, `active_skill_compounding_ignites`; types include Hit, CreatesGroundEffect, Detonator. No ground or Ignited Ground stat.
- Ball Lightning: a separate stat set labelled "Ignited Ground" with `fakeHit = true`; PoB computes the fake hit's ailments using the stat set's crit chance (CalcOffence 4915: fake hit AverageHit set to 0, "Fake hit damage is only used for Ailments").

## Capture notes

PoB is a community model of the game. Where its chill flag (1% of threshold) disagrees with the glossary (chills under 30% ignored, R-0231), the client text is the stronger source.
