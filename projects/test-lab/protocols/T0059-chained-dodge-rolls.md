---
id: T-0059
title: Are chained dodge rolls 24% faster than running?
summary: Metres a second of chained dodge rolls divided by running, over the same straight line, from a 60 fps recording.
game_version: 1.0.1
status: parked
known_by: theoretical
answers: mechanics/map-speed, whether dodge rolling can stand in for Blink
best_answer: Yes, 1.24 times running with no roll gear and 1.51 times with Decree of Flight (30%) and Rune of Liberation. PoB's formula, about 75% sure.
---

## Question and best answer now

PoB gives a roll 4.6 m in 1 s, against 3.7 m run in the same time, and movement speed helps both alike [R-0711, S-0599]. It assumes no pause
between rolls. When a roll was 3.7 m, players found no gain over running, which fits the same formula. Best answer: 1.24, about 75% sure.

## Hypotheses

- **H1** Rolls chain without a pause: rolling / running = 1.24 (4.6 / 3.7).
- **H0** Each roll loses 0.15 s or more to recovery: the ratio is 1.08 or less.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Ground passed under the character | screen recording at 60 fps, whole screen | frame-to-frame shift of the ground, by script |
| Movement speed | F8 screenshot of the character sheet | OCR |

## Fixed conditions

- Same character, gear, zone and straight line, no monsters, no Onslaught or other timed speed buff. Blink switched off. No sprinting.
- Zoom unchanged. Only the way of moving differs.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0059-C` | run | 5 |
| Variable | `T0059-V` | dodge roll again the moment it is possible | 5 |

## Steps (owner)

1. In a cleared, straight area, press F8 with the character sheet open.
2. Start the recording and run in a straight line for 8 seconds. Do 5 takes.
3. Do 5 takes in the same place, tapping the dodge key quickly for 8 seconds. Let go between taps, because holding it sprints.

## Analysis (Claude)

1. Take the ground's shift from second 1 to second 7 of each take and average it per second.
2. Ratio = median of the rolling takes / median of the running takes, with a 90% range by resampling.
3. The control takes must agree within 3%, else the run is void.

## Pass/fail

- 1.18 or more, with the whole range above 1.13: H1. Rolling stands in for Blink as calculated.
- 1.13 or less: H0. Correct the formula by the time measured per roll.

## Result

Not run.
