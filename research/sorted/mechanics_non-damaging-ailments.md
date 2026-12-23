---
id: S-0030
title: Non-damaging ailments and buildup: shock, chill, freeze, electrocute, pin, stun
summary: Shock 20% taken, chill 30-50% slow, freeze/electrocute/pin/heavy stun buildup, light stun, priming.
domain: mechanics
from: [R-0060, R-0063]
game_version: 1.0.0
status: curated
---

## Claims

- Non-damaging ailments are Chill, Freeze, Shock, Electrocute; elemental ailments are Ignite, Chill, Freeze, Shock, Electrocute (1.0.0) [R-0063].
- Shock: target takes 20% increased damage; 4 s on players, 8 s on non-players; lightning hits shock with 1% chance per 4% of the target's ailment threshold dealt (1.0.0) [R-0063]; BaseShockMagnitude 20, ShockChanceMultiplier 25 [R-0060].
- PoB applies shock as "increased damage taken" (additive with other increased damage taken), scaled by shock magnitude mods, capped by maximum shock; it computes shock chance from damage after enemy mitigation (1.0.0) [R-0060].
- Chill slows; 2 s players, 8 s non-players; magnitude from chilling damage vs ailment threshold, minimum 30%, default maximum 50%; cold hits chill without a chance; chills under 30% are ignored (1.0.0) [R-0063]; ChillEffectMultiplier 100, ChillMaxEffect 50 [R-0060].
- PoB chill magnitude = 100 x (cold damage / threshold) x effect mod; PoB marks a hit as chilling when cold damage exceeds threshold / 100 (1.0.0) [R-0060].
- Slows: 15%/30%/50% less effect on Magic/Rare/Unique, 10% less per extra player, never below 25% of base speed; multiplicative with each other (1.0.0) [R-0063].
- Freeze: cannot move or act; 4 s non-players, 2 s players; cold hit damage builds freeze until 100%; can be consumed 1 extra time from Rares, 2 from Uniques (1.0.0) [R-0063].
- Electrocution: interrupts and prevents actions, 5 s default; only lightning damage from specific skills or effects builds it; extra consumes as freeze (1.0.0) [R-0063]; ElectrocuteDuration 5000 ms, player 2000 ms [R-0060].
- Pinned: buildup from certain skills; stops moving, being moved, evading; light stun on pin; 3 s (2 s players); extra consumes as freeze (1.0.0) [R-0063].
- Primed for immobilisation at 40% buildup (Normal), 50% Magic, 60% Rare, 70% Unique (freeze, electrocute, heavy stun, pin) (1.0.0) [R-0063].
- Elemental ailment threshold: higher means less chance and less freeze/electrocute buildup; a player's is half their life (1.0.0) [R-0063]; PlayerAilmentThresholdLifeFactor 0.5 [R-0060].
- PoB buildup % per hit = hit damage x DamageScale / enemy poise threshold x (1 + inc) x more x 100, DamageScale Freeze 2.1, Electrocute 1.7, HeavyStun 0.58, Pin 4.2; freeze from cold, heavy stun from all types, electrocute and pin only from granted sources (1.0.0) [R-0060].
- Light stun: any hit can, chance from damage vs maximum life up to 100% at 100% of life, under 15% treated as 0 (1.0.0) [R-0063]; LightStunMinimumChance 15 [R-0060].
- Cold hits apply Chill and build Freeze but cannot build Heavy Stun (1.0.0) [R-0063].
- Heavy stun: stun bar fills from hit buildup; harder to heavy stun again shortly after; players and minions usually cannot be heavy stunned (1.0.0) [R-0063].
- Player physical and player melee damage each get 50% more light stun chance and heavy stun buildup, multiplicative (1.0.0) [R-0063]; monster physical 100% more, monster melee 33% more [R-0063] [R-0060].
- Daze: 8 s, dazed enemy takes 50% more stun buildup (1.0.0) [R-0063].
- Player stun threshold = maximum life; stun chance below 10% treated as 0 (players) (1.0.0) [R-0063].

## Conflicts

- Chill threshold: game text ignores chills under 30% [R-0063]; PoB treats any hit over 1% of threshold as chilling [R-0060]. Light stun minimum: 15% (enemy keyword) vs 10% (player stun threshold keyword) [R-0063], probably different rules for enemies and players. Heavy stun from cold: game text says cold cannot build it [R-0063]; PoB's buildupTypes.HeavyStun includes Cold [R-0060].

## Gaps

- Exact light stun formula (LightStunRatioScale 58 / player 44 meaning).
- PoB buildup average ignores enemy mitigation while its min/max include it; which the game uses is unknown.
- Electrocute buildup sources in 1.0 not catalogued.
