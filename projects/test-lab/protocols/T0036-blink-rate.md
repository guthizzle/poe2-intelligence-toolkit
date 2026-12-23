---
id: T-0036
title: How often can a Temporalis Blink be cast in 1.0?
summary: Does Blink's cast time add to its cooldown in 1.0, from camera jumps in a guided recording.
game_version: 1.0.0c
status: answered
known_by: in-game measurement [R-0386]
answers: S-0252
best_answer: Partly. 1.0 starts cooldowns when the effect begins, so the wind-up before the teleport is added; how long that is, is not in the data.
---

## Question and best answer now

Until 1.0 the cooldown started on use, so Blinks came every max(cooldown, cast
time). In 1.0 it starts when the skill's effect begins (S-0252), so the part of
the cast before the teleport is added. Best guess: a small addition.

## Hypotheses

For `gemling-a` (PoB: cooldown 0.561 s, cast 0.31 s):

- **H1** The teleport comes at the start of the cast: a Blink every 0.56 s.
- **H0** The teleport comes at the end of the cast: a Blink every 0.87 s.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Seconds between camera jumps | the app, `T0036` (guided, spoken; half-size screen pictures at 30 per second) | `blink_rate.py` |
| Gem level and quality | Ctrl+C on Blink | `gem.txt` |

## Fixed conditions

One character with Temporalis and Blink, unchanged gear, one open area, no
monsters. If gear changed since the PoB file, work out both numbers again.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `run` | run in a straight line, 4 s | about 110 frames |
| Variable | `blink` | tap the dodge key as fast as possible, 20 s | 8 Blinks at a 1.4 s cooldown, more if shorter |

Every gap between two Blinks is its own reading, so one run is enough.

## Steps (owner)

1. Stand in the hideout (no monsters) and start T-0036 in the test pool app.
2. In game, press Ctrl+C on Blink and Temporalis. The voice then tells you when to run and when to tap the dodge key.

## Analysis (Claude)

`python projects/test-lab/blink_rate.py <folder>/frames/screen`

## Pass/fail

- Invalid under 8 jumps.
- H1 if the median is 0.63 s or less; H0 if it is 0.80 s or more.
- In between: the difference from 0.56 s is the wind-up. Use it as measured.

## Result

**Answered 2026-12-22 (R-0386).** 13 Blinks, median gap 1.54 s (1.47 to 1.60)
against a 1.41 s cooldown worked out from the copied gem and Temporalis. The
excess, 0.13 s, falls between the two thresholds, so by the rule above it is
used as measured. It includes the time between taps: the character runs until
the last picture before every teleport, so the real wind-up is smaller. The full
0.7 s cast is ruled out. Plan with cooldown + 0.06 to 0.13 s.

A first run (R-0383) gave only 5 Blinks and is superseded. Times were read from
the pictures by Claude; `blink_rate.py` marks 2 to 5 pictures per Blink here.
