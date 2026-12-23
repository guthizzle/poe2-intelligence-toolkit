---
id: T-0053
title: How long is one round of perfectly timed Snipes?
summary: Seconds between perfect Snipe hits held back to back, divided by the attack time on the skill's panel.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Snipe Gemling, one hit, at about 18 to 22M Full DPS (PoB says 21.3M), and every other Snipe build
best_answer: About 1.4 attack times, likely 1.3 to 1.55. The release part is well supported, the recovery after it is inferred.
---

> Parked: run it only if the owner picks a build it decides.

## Question and best answer now

PoB 0.27.0 counts one Snipe every 1.33 attack times. That 1.33 is `channel_end_duration_as_%_of_use_time`, the longest the shot can
be held, not a whole round. The perfect window opens at 1.00: the 0.1.1 patch notes say "the attack time matches the time until a
perfect strike". The recovery after the release isn't published. The gem's `channel_skill_end_animation_duration_multiplier_permyriad`
is 2500, a quarter, so the best answer is a release at 1.05 to 1.3 and 0.25 more for the recovery.

## Hypotheses

Q is the time between two perfect hits divided by the attack time shown in the game.

- **H1** The recovery is about a quarter: Q is 1.55 or less.
- **H0** The recovery is a whole attack time or the 133%: Q is 2.0 or more.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 60 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Attack time on Snipe's panel | one frame of the skill panel | Claude |
| Perfect or not | the explosion, in frames saved at each step | Claude |

## Fixed conditions

- Snipe with no supports, the same bow throughout, no temporary attack speed (no Rage, charges or Onslaught).
- One boss that stands still and dies in 20 shots or more.
- Hold the next Snipe down at once after each release.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0053-C` | the bow's plain attack, held down | 2 |
| Variable | `T0053-V1` | perfect Snipes back to back for 15 s | 4 |

The control shows that the recording finds the attack time the game displays.

## Steps (owner)

`app/pool/parked/T0053.txt`:

1. Open the skill panel so that the attack times of Snipe and the plain attack show, and record it for 3 seconds.
2. Start the recording, hold the plain attack at the boss until it ends. Twice.
3. Start the recording, fire perfect Snipes one after another until it ends. Four times.

## Analysis (Claude)

1. Track the bar and take the time of each drop.
2. Control: the median gap must be within 5% of the shown attack time, otherwise the recording is not good enough.
3. Keep the gaps between two perfect Snipes in a row. Q is the lower quartile of the gaps divided by the attack time, because a slow
   finger only makes gaps longer.

## Pass/fail

- **H1** if Q is 1.55 or less over at least 12 gaps.
- **H0** if Q is 2.0 or more.
- In between: use the measured Q in place of 1.33.

## Result

Not run.
