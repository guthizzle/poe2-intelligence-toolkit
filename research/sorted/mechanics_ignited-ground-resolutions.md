---
id: S-0219
title: Ignited Ground open points resolved from 1.0 client data
summary: Trail of Fire and Burning Ground on Death are Ignited Ground; Flame Breath is not; waystone value is an ignite base.
domain: mechanics
from: [R-0230, R-0231, R-0232, R-0235, R-0236]
game_version: 1.0.0
status: curated
---

## Claims

- Monster mods "Trail of Fire" (FlameWalkerDaemon, twin of LightningWalkerDaemon) and "Burning Ground on Death" are displayed with the IgnitedGround keyword link in client data, so both create Ignited Ground (1.0.0) [R-0235]
- Flame Breath's "Immolation radius is 2 metres" is its secondary hit area; its text and stats never mention Ignited Ground; it ignites through hits with 200% more Flammability, 60% less ignite magnitude and compounding (1.0.0) [R-0236] [R-0232]
- Ignited Ground ignites only once Flammability reaches 50%; Birth of Fury's "Flammability cannot be inflicted on you" (stat cannot_gain_flammability) therefore removes the only way ground can ignite the wearer (1.0.0) [R-0231] [R-0236]
- Ignited Ground is an Elemental Ground Surface, so Coagulation's "20% more Area of Effect of Ground Surfaces you create" covers ground you create (1.0.0) [R-0231] [R-0236]
- Ground ignites are ignites "as if they had [hit]"; chance-to-inflict-ailment modifiers raise the flammability they add (1.0.0) [R-0231]
- Flamewalker's ignite base uses secondary_minimum/maximum_base_fire_damage (secondary damage, not unscalable); Oil's bonus is explicitly "unscalable"; Burning Inscription uses "base fire damage equal to % maximum mana"; Beira's Anguish "as though dealing fire damage equal to 500% of maximum Life" (1.0.0) [R-0232] [R-0236]
- PoB runs skill grounds as a fake hit used only for ailments and applies the stat set's crit chance to it (Ball Lightning's Ignited Ground set) (1.0.0) [R-0232]
- Waystone "of Flames" tiers carry hidden map_base_ground_fire_damage_to_deal_per_10_seconds 2000/4000/6000/6000; the ignited_ground ground buff is an AilmentApplicationAura with no damage stat, unlike the Sanctum "Burning Ground" which has fire damage taken per minute (1.0.0) [R-0235] [R-0230]
- Whirling Slash and Whirlwind Lance carry the skill type InteractsWithElementalGround, so elemental ground is what makes their whirlwinds "Elemental" (1.0.0) [R-0236]
- Lasting Ground has no crafting type or tier, the same as Persistent Ground III ("can no longer be obtained") (1.0.0) [R-0235] [R-0236]
- Zalatl's Ire has no modifier rows in the 1.0 client tables or on poe2db; Requiem is a cold crossbow skill with no ground (1.0.0) [R-0235] [R-0236]

## Conflicts

- None.

## Gaps

- Whether ground "as though dealing" ignites roll crits in game (PoB says yes for skills with a crit chance).
- How the hidden waystone value maps to the ignite on players (it is not a direct burn, R-0230, but the scaling is not shown).
