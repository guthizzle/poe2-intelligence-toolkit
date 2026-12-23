---
id: S-0220
title: Stun and buildup details in 1.0: cold and heavy stun, light stun formula, thresholds, mitigation
summary: Cold cannot build heavy stun (game and PoB agree); light stun 100% at max life, ratio-scale constants unexplained.
domain: mechanics
from: [R-0240, R-0241, R-0242]
game_version: 1.0.0
status: curated
---

## Claims

- Cold hits apply Chill and build Freeze but cannot build Heavy Stun (1.0.0) [R-0240].
- PoB lists Cold in its heavy stun buildup types but adds `ColdCannotHeavyStun` to every build's base mods, and its buildup code skips any type with a `<Type>Cannot<Ailment>` flag, so PoB also builds no heavy stun from cold (1.0.0) [R-0242].
- Light stun: any hit has a chance from damage dealt, 100% base chance at 100% of the target's maximum life, chances under 15% count as 0; physical and player melee each 50% more (multiplicative for players); monster physical 100% more, monster melee 33% more (1.0.0) [R-0240].
- Player stun threshold = maximum life; chance scales down linearly below it; under 10% counts as 0 (keyword) (1.0.0) [R-0240], while the client constant LightStunMinimumChancePlayer is 15 [R-0241].
- Client constants: LightStunRatioScale 58, LightStunRatioScalePlayer 44, LightStunMinimumChance 15; HeavyStunDamageScale 0.58 (player 0.65); FreezeDamageScale 2.1 (player 2.0); ElectrocuteDamageScale 1.7; *ThresholdModifier 500 and *ModifierDuration 14-16.5 s per type (1.0.0) [R-0241].
- No client text, constant name or PoB code states how LightStunRatioScale enters the chance; PoB never uses it and computes no light stun chance for the player's hits on enemies; its own self-stun chance is `200 x damage / stun threshold` with a hard-coded 200 (1.0.0) [R-0242].
- Enemies have separate Stun, Freeze, Electrocute and Pinned thresholds (keywords); a higher Elemental Ailment Threshold lowers freeze and electrocute buildup (1.0.0) [R-0240]. PoB uses one poise table by level times the matching threshold modifiers [R-0242].
- Buildup and light stun are worded "based on the damage dealt"; where the game means before mitigation it says "Pre-mitigation" (bleed, poison) (1.0.0) [R-0240].

## Conflicts

- Light stun minimum for players: keyword 10% vs constant LightStunMinimumChancePlayer 15 [R-0240] vs [R-0241].
- The library's earlier note "PoB lets cold build heavy stun" (S-0030 conflict line, from R-0060) is wrong once CalcSetup is read [R-0242].

## Gaps

- Role of LightStunRatioScale 58/44 (no source). In-game test written on mechanics/buildup-and-stun.
- Whether buildup uses damage after mitigation (wording suggests yes; no test).
