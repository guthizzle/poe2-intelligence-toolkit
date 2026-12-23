---
id: T-0044
title: Does Shocked Ground shock a boss again right after Siphoning Strike uses up the Shock?
summary: Strikes needed to gain 3 Power Charges from Siphoning Strike on a boss standing in Charged Mark's Shocked Ground.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Siphoning Strike Deadeye at 5.4M (every strike releases a shockwave), 4.0M (two a second) or 2.4M (one a second)
best_answer: Likely yes (game text): Shocked Ground "Shocks those standing in it", with no interval named. Not tested.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Siphoning Strike consumes the target's Shock to release its shockwave and gives one Power Charge
[gem/siphoning-strike]. Charged Mark lays Shocked Ground under the boss when the mark activates [gem/charged-mark], and
Shocked Ground "Shocks those standing in it, and lasts 6 seconds by default" [keyword/shocked-ground]. The text names
no interval, so the ground should shock the boss again before the next strike. Likely, not tested.

## Hypotheses

Each Shock used up gives exactly one Power Charge, so charges count shockwaves.

- **H1** The ground shocks again before the next strike: 3 Power Charges after 3 strikes.
- **H0** The ground shocks on an interval, or once per target: more than 3 strikes for 3 charges, or never 3.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Power Charge count over time | screen recording at 30 fps, buff icon counter | frames read by a tool, not by eye |
| Mana over time (each strike's cost marks one strike) | the same recording, `mana_text` region | `testlab.py track`, `steps` |
| Gem and support text | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

The build's Deadeye with Called Shots and Sniper's Mark, Charge Regulation switched off (it spends the charges), no other
Power Charge source, no other source of Shock (Herald of Thunder off), maximum 3 Power Charges, about 2.8 strikes a second.
One boss that stands still, nothing else near. Start each take with no Power Charges.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0044-C` | Charged Mark taken out, so no Shocked Ground | 5 |
| Variable | `T0044-V1` | Charged Mark in | 5 |

## Steps (owner)

`app/pool/parked/T0044.txt`: hold Siphoning Strike on the boss for 10 seconds per take, then wait 20 seconds for the charges to run out.

## Analysis (Claude)

1. Mark every strike by its Mana cost, and every rise of the Power Charge counter.
2. From the first rise, count strikes until the counter shows 3. One rise per strike means every strike found the boss Shocked.
3. Waves a second = rises divided by the time between the first and the third. Full DPS = 0.83M + 1.60M x waves a second.

## Pass/fail

- H1 if the control never gains a charge and the variable reaches 3 charges within 3 strikes in at least 4 of 5 takes.
- H0 if the median is 5 strikes or more; the measured waves a second replaces 2.8 in the build's numbers.
- In between: repeat with 10 takes.
- Inconclusive if the control gains charges.

## Result

Not run.
