---
id: S-0222
title: Hit maths details in 1.0: crit accuracy re-roll, more-multiplier rounding, added-damage effectiveness
summary: Attack crit second hit roll likely; no added-damage effectiveness stat in 1.0; more rounding untested.
domain: mechanics
from: [R-0240, R-0242, R-0245, R-0246, R-0248, R-0090]
game_version: 1.0.0
status: curated
---

## Claims

- Accuracy is used only to hit with Attacks; spells have no accuracy check (1.0.0) [R-0240].
- PoB multiplies attack crit chance by hit chance (a second accuracy check on a crit), citing a 2013 PoE1 staff post (1.0.0) [R-0242].
- Mobalytics PoE2 guides say a crit that passed the hit check must pass a second roll against the same chance to hit or is downgraded to a normal hit (still hits) (1.0.0, guide dated 2026-12-09) [R-0246].
- No client glossary text ties crits to accuracy or evasion (1.0.0) [R-0240].
- No 1.0 skill stat set carries an added-damage effectiveness stat (stats exist in Stats.csv but no skill uses them) (1.0.0) [R-0245]; PoB applies flat added damage at full value, times the skill's base multiplier, and no PoB skill has an AddedDamage multiplier [R-0242].
- In 1.0 no "Adds X to Y Damage to Spells" mod can roll (all 89 SpellAdded* mods have zero spawn weight) and no unique in D-uniques adds flat spell damage (1.0.0) [R-0245].
- Concoction skills have "Added Attack Damage effectiveness" (e.g. Explosive Concoction 100-408%) (1.0.0) [R-0090].
- PoB rounds each store's product of more modifiers to 2 decimals (1.0.0) [R-0242].
- The in-game tooltip uses unrounded base damage where PoB rounded (243.4 x 5.54 = 1348 vs 1346) (0.1) [R-0248].

## Conflicts

- None between sources; the crit re-roll has PoB + community guide text but no PoE2 developer source or numeric test [R-0242] [R-0246].

## Gaps

- Whether the game rounds more products (tests written on mechanics/damage-calculation).
- PoE2 test of the crit re-roll (test written on mechanics/damage-calculation).
