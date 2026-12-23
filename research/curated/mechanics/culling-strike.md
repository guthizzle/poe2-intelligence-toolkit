---
id: mechanics/culling-strike
title: Culling Strike, and where to see it in Path of Building
summary: Culling kills at 35/20/10/5% life (Normal to Unique), it isn't a chance. PoB: Calcs tab, Other Effects.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0549]
updated: 2026-12-22
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

There is no culling strike chance to look up. A hit that has Culling Strike always kills an enemy that is already at or
below a life threshold: 35% for Normal, 20% Magic, 10% Rare, 5% Unique. In Path of Building it is on the **Calcs tab,
"Other Effects" box, "Culling Strike" line**, with the working on hover. "Culling DPS" in the left sidebar is the damage
it is worth [S-0549].

## How it works

- The threshold is checked before the hit's damage is applied (unverified for 1.0: only the glossary says so, and its
  version is unknown) [S-0549].
- Increased Culling Strike Threshold multiplies it: 5% with 100% increased is 10% [S-0549].
- On a boss the 5% is worth about 5.3% more damage (100 / 95 = 1.0526) [S-0549].

## Seeing it in Path of Building

1. Make the attack your main skill, with something that culls (Culling Strike I or II needs an Attack that Hits).
2. Set the enemy to a boss in Config, or tick that it is Rare. The two supports only cull Rare and Unique targets.
3. Open Calcs and find "Culling Strike" under "Other Effects". If the line is missing, nothing in the build culls [S-0549].

## Numbers

| Enemy | Killed at or below |
|---|---|
| Normal | 35% life |
| Magic | 20% |
| Rare | 10% |
| Unique | 5% |

## How sure this is

- **Verified**: the thresholds (1.0.0c client constants and PoB 0.27.0 agree, and so does the game glossary), the PoB source, and seven headless runs:
  0 without a culling support, 5% with one on a boss, 0 on a skill that isn't an attack [S-0549].
- **Unverified**: how it looks in the PoB window, which was not opened, and all of it in game. The tab, box and label names are read from its source.

## Pitfalls

- When only your Critical Hits cull, PoB shows a smaller number that mixes in crit chance and hits per second. It is an
  average for the DPS figure, not the threshold and not a chance [S-0549].

## Open questions

None open.
