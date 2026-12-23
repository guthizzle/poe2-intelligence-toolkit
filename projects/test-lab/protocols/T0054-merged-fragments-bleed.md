---
id: T-0054
title: Does one Bleeding take the damage of all merged fragments?
summary: Boss life lost in the 9 s after one point-blank Fragmentation Rounds shot that bleeds, divided by the life the shot itself takes.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Fragmentation Gemling, merged bleed, at 28.9M Full DPS (one merged Hit) or about 5M (twelve separate Hits)
best_answer: Yes, likely. The keyword says the fragments combine their damage into a single Hit, and Bleeding is a share of the Hit that inflicted it.
---

> Parked: run it only if the owner picks a build it decides.

## Question and best answer now

"Merging Crossbow bolts have fragments that can hit the same target at the same time to combine their damage into a single Hit"
[keyword/merging]. Bleeding is 30% of the Hit's physical damage a second for 8 seconds on monsters [keyword/bleeding], and Fragmentation
Rounds deals only physical damage [gem/fragmentation-rounds]. So the Bleeding should be based on the sum. Two players on the official
forum describe the merging (threads 3609868 and 3828780); one of them expects ailments to follow and says he has no data.

## Hypotheses

R is the life the boss loses from 0.5 to 9 seconds after the shot lands, divided by the life the shot itself takes.

- **H1** One merged Hit: R is about 2.4 (more when the boss has armour, which Bleeding ignores).
- **H0** Separate Hits: only the strongest fragment's Bleeding counts, so R is about 0.2 to 0.3.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Bleeding icon under the bar | the same recording | Claude, from saved frames |
| Gem and crossbow | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- Fragmentation Rounds with no supports. No other source of Bleeding, Ignite or Poison, and no Crimson Assault.
- The crossbow has "The final bolt of Crossbow Attacks inflicts Bleeding on Hit" and loads one additional bolt.
- One boss that stands still and dies in 10 to 40 shots. Stand against it.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0054-C` | first bolt of a full clip only (no Bleeding) | 3 |
| Variable | `T0054-V1` | both bolts of the clip, the second one bleeds | 6 |

## Steps (owner)

`app/pool/parked/T0054.txt`:

1. Copy the text of the gem and the crossbow with Control C.
2. Reload, stand against the boss, start the recording, fire one bolt after the beep, then don't attack until it ends. Three times.
3. Reload, start the recording, fire both bolts after the beep, then don't attack until it ends. Six times.

## Analysis (Claude)

1. Track the bar. Each bolt is one sudden drop; the tail is everything lost from 0.5 to 9 s after the last drop. R = tail / last drop.
2. Throw out takes with a missing drop or a third one.

## Pass/fail

- **H1** if at least 5 of 6 variable takes have R of 1.2 or more and no control take has R above 0.1.
- **H0** if every variable take has R of 0.5 or less.
- In between: part of the fragments merged. Use R / 2.4 as the merged share.

## Result

Not run.
