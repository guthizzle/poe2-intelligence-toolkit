---
id: S-0029
title: Damaging ailments: ignite and bleed (shared rules with poison)
summary: Ignite (20%/s fire, 5 s, flammability chance), bleed (30%/s phys, 8 s, moving/aggravated x2), magnitude, stacking.
domain: mechanics
from: [R-0060, R-0063]
game_version: 1.0.0
status: curated
---

## Claims

- Damaging ailments are Bleeding, Ignite and Poison; ailments are Bleeding, Ignite, Chill, Freeze, Shock, Electrocute, Poison (1.0.0) [R-0063].
- Ignite: Fire DoT, 5 s base; magnitude 20% of the hit's fire damage per second, from the final hit damage but not target-side modifiers; not affected by modifiers to damage you deal (1.0.0) [R-0063]; game constants IgniteHitDamagePercentPerMinute 1200, BaseIgniteDuration 5 [R-0060].
- Ignite chance comes from Flammability on the target: base 1% per 5% of the target's ailment threshold dealt as fire; applied before the hit's own ignite roll; instances stack to 100%, each 8 s; ailment-chance modifiers raise flammability magnitude (1.0.0) [R-0063]; IgniteChanceMultiplier 20, BaseFlammabilityDuration 8 [R-0060].
- Non-hit ignites (Ignited Ground) inflict flammability but ignite only at 50% total flammability (1.0.0) [R-0063]; NonHitFlammabilityPermyriadThresholdToIgnite 5000, IgniteNonHitFlammabilityModifier 0.8 [R-0060].
- Bleeding: Physical DoT, 8 s on non-players, 5 s on players; magnitude 30% of the hit's pre-mitigation physical damage per second; needs a source of bleed chance; +100% extra damage while the target moves or if Aggravated; bypasses energy shield (1.0.0) [R-0063]; BleedingHitDamagePercentPerMinute 1800 [R-0060].
- Aggravated bleed treats the target as moving; aggravated ignite deals 100% extra damage; each instance stays aggravated until it expires, independently (1.0.0) [R-0063].
- Bloodstained: bleeding enemies gain it after 6 s total bleeding; builds 100% faster when moving or aggravated (1.0.0) [R-0063] [R-0060].
- Compounding Ignite: re-igniting with the same skill use removes the old ignite and multiplies the new one's magnitude by the number compounded (1.0.0) [R-0063].
- Ailment Application modifiers apply to bleed, poison and shock chance, flammability magnitude, and freeze and electrocute buildup (1.0.0) [R-0063].
- Magnitude modifiers come from the applier and multiply with effect modifiers from the target (1.0.0) [R-0063].
- PoB: only one instance of an ignite or bleed counts by default (maxStacks 1), raised only by "<ailment> can stack" effects; with many applications PoB shifts the expected roll towards the top of the hit range (1.0.0) [R-0060].
- PoB ailment DPS = pre-mitigation hit (crit included) x base % x magnitude mod (inc x more) x effect mod x faster/slower rate x number counted x (1 - resist) x damage taken; duration = base x duration mod / rate (1.0.0) [R-0060].
- PoB bleed and poison chance = base x (1 + inc) x more, capped 100; ignite chance from damage/threshold x 20 (1.0.0) [R-0060].

## Conflicts

- None found.

## Gaps

- Ignite and bleed stack limits in 1.0 game data (PoB assumes 1; game text says debuffs of one type keep only the strongest unless stated).
