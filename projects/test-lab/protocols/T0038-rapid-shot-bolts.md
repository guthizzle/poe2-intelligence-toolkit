---
id: T-0038
title: Do all of Rapid Shot's extra bolts hit the same enemy, and does each shot cost Mana?
summary: Mana gained per shot with Thief's Torment, with and without Multishot I, from the Mana number on screen.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: R-0348 (Rapid Shot Deadeye at 20M or 8.4M)
best_answer: Yes to both (game text): extra crossbow bolts fire in sequence and can hit one target; ammo skills pay on use.
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

The Rapid Shot Deadeye reads 20M only if every extra bolt hits the same enemy.
The glossary says crossbow projectiles can, and the 1.0 notes say ammo skills
pay their cost on use [R-0348]. Likely, not tested.

## Hypotheses

Thief's Torment gives 15 Mana per enemy hit. Multishot I adds two projectiles.

- **H1** All three bolts hit one enemy: 45 Mana gained a shot in the variable run.
- **H0** One bolt hits: 15 Mana gained a shot in both runs.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Mana over time | `capture.ps1` region `mana_text`, 20 fps | `testlab.py track`, `steps` |
| Bolts fired over time | the same capture, region over the ammo count (box from one F8 screenshot) | `testlab.py track` |
| Gem level, supports, ring text | Ctrl+C at the start of each run | `testlab.py item` |

## Fixed conditions

One character, one crossbow, Rapid Shot at one gem level with no other support,
Thief's Torment worn, no other Mana on hit or leech, no flasks. One single large
target that survives 5 seconds (a map boss, or a campaign boss with a weak
crossbow), at point-blank range with nothing else near.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Cost | `T0038-A` | fire at empty air | 3 |
| Control | `T0038-C` | fire at the target, no Multishot | 3 |
| Variable | `T0038-V` | fire at the target, Multishot I socketed | 3 |

Also fire run A once with Multishot I socketed, because it can change the cost.

## Steps (owner)

1. Start the capture and press Ctrl+C on Rapid Shot, then on the ring.
2. Hold Rapid Shot at empty air for 3 seconds. Your Mana should drop.
3. Without waiting, stand against the target and hold Rapid Shot on it for 3 seconds.
4. Repeat steps 2 and 3 twice more.
5. Socket Multishot I, press Ctrl+C on Rapid Shot, and repeat steps 2 to 4.
6. Press Enter to stop the capture.

## Analysis (Claude)

1. Track Mana and the ammo count for each 3-second hold; drop frames at full Mana.
2. Cost per shot = Mana lost / bolts used in the air runs, after regeneration.
3. Gain per shot = Mana change / bolts used on the target + cost per shot.

## Pass/fail

- H1 if the variable gain is 36 or more a shot and the control is 12 to 18.
- H0 if the variable gain is 12 to 18 a shot.
- In between, divide by 15: that is the real number of bolts that hit.
- Per-shot cost is proved if the air runs lose Mana on every shot, not only on reload.
- Inconclusive if the control is outside 12 to 18: something else gives or takes Mana.

## Result

Not run.
