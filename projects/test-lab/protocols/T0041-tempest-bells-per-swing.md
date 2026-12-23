---
id: T-0041
title: Does one Siphoning Strike shockwave ring every Tempest Bell around a boss?
summary: Mana gained with Thief's Torment from one Siphoning Strike on a shocked boss with 0, 1 and 2 bells down.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: R-0358 (Siphoning Strike and Tempest Bell Invoker at 19 to 23M, or 10M with one bell)
best_answer: Likely yes (game text): each bell hit makes its own shockwave and the 0.3 s limit is per bell. Not tested.
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

Tempest Bell releases a shockwave when hit. Siphoning Strike releases its own
shockwave when it consumes Shock. The build needs that one wave to ring every
bell, and every bell's wave to hit the boss [R-0358]. The text supports it.
Likely, not tested.

## Hypotheses

Thief's Torment gives 15 Mana per enemy hit with attacks. The strike and its
shockwave are two hits, and each bell wave is one more.

- **H1** Every bell rings: 15 x (2 + bells), so 45 Mana with one bell and 60 with two.
- **H0** Only one bell wave counts: 45 Mana with one bell and with two.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Mana over time | `capture.ps1` region `mana_text`, 20 fps | `testlab.py track`, `steps` |
| Gem levels, ring text | Ctrl+C at the start | `testlab.py item` |
| Moment of each strike | the last cost and gain before the owner stands still for 2 s | the same Mana track |

## Fixed conditions

One character with a quarterstaff, Tempest Bell at gem level 8 or higher (limit 2 from
level 8, 3 from 16; two bells, because a bell only lasts 6 s and each needs 4 Combo),
Siphoning Strike with no support, Thief's Torment worn, no other Mana on hit, no
leech, no flasks, Mana below half before each strike. One unique boss that
stands still, all bells within 2 m of it, nothing else near. The boss is Shocked
(icon visible) before each strike.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0041-C` | no bell | 3 |
| Variable 1 | `T0041-V1` | one bell | 3 |
| Variable 2 | `T0041-V2` | two bells | 3 |

## Steps (owner)

`app/pool/T0041.txt`: each take records from before the first bell until the owner stands still after the strike.

## Analysis (Claude)

1. `python testlab.py session <folder>`; take the last strike in each take.
2. Mana jump = settled Mana after the strike minus Mana just after its cost, net
   of regeneration (`testlab.py gain`). Wait for the number to stop sloping: it
   may roll for about 0.6 s (R-0382).
3. Bell waves = (jump - control jump) / 15. The Shock icon after the strike shows
   whether the bells re-shocked the boss.

## Pass/fail

- H1 if V2 shows 1.6 or more bell waves and V1 shows 0.5 to 1.5.
- H0 if V1 and V2 each show 1.4 or fewer.
- In between: the count replaces the model's waves per swing.
- Inconclusive if the control is not 25 to 35 Mana, or a strike hit an unshocked boss.

## Result

Not run.
