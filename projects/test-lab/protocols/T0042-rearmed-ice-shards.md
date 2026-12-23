---
id: T-0042
title: Do Ice Shards re-armed by Izaro's Prototype regain their full damage by the next pulse?
summary: Boss life lost to the first pulse after a long wait against the pulses that follow it.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: R-0360 (Minefield Infiltrator at 11.7M, or about 6.5M without the bonus)
best_answer: Likely yes (gem text): the bonus counts time since arming, and the pulse re-arms the shard. Not tested.
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

Ice Shards deal up to 400% more damage 2 s after arming. Izaro's Prototype sets
them off and re-arms them with each pulse [R-0360]. The text says the bonus
depends on time since arming, so a pulse 2.5 s later should hit at full damage
if re-arming is instant. If the 1.5 s arming time applies again, only half the
bonus or less is back. Likely instant, not tested.

## Hypotheses

Ratio = life lost to the second and later pulses / life lost to the first pulse.

- **H1** The full bonus returns: ratio about 1.
- **H0** The bonus never returns: ratio about 0.2.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | `capture.ps1`, 20 fps | `projects/burst-meter` |
| Gem levels, tree | Ctrl+C on the gems at the start | `testlab.py item` |
| Pulses and shards | the app's `screen` pictures | frames read by Claude |

## Fixed conditions

One Infiltrator with Izaro's Prototype, no added cooldown recovery (pulse every
2.5 s), Ice Shards with no support, no other damage source, no curses, no
damage over time. One unique boss that stands still and loses less than 60% of
its life in a run. Exactly one clip of at least 16 shards within 2 m of the boss.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0042-C` | the first pulse that sets the shards off, at least 3.5 s after the clip (normally the 2nd pulse) | 3 |
| Variable | `T0042-V` | the pulses after it, until the totem ends (10 s, so about two) | 3 |

## Steps (owner)

`app/pool/T0042.txt`. The totem lasts 10 s, so each round ends when it is gone.

## Analysis (Claude)

1. Find each step down in the boss's life bar and its time.
2. Use as control only a pulse at least 3.5 s after the clip was fired; the pulse
   before that hits shards that are not fully charged.
3. Ratio = mean of the later pulses / control. Report the time between pulses.

## Pass/fail

- H1 if the ratio is 0.85 or more.
- H0 if the ratio is 0.35 or less.
- In between: the ratio times 5 replaces the bonus in R-0360's model.
- Inconclusive if two controls differ by more than 20%.

## Result

Not run.
