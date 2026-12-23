---
id: T-0039
title: Does Viper's Bite convert poisons over the poison limit?
summary: Life-bar loss rate after Viper's Bite with 3 and then 9 Viper Strikes stacked first.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: S-0256 (dagger poison Assassin at 22M or 1.8M), skills/vipers-bite
best_answer: Yes, likely (gem text "all regular Poison on the target"; a community guide says over-limit poisons stay applied).
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

Regular poisons over the limit deal no damage. Viper's Bite turns "all regular
Poison on the target" Necrotic, which has no limit [S-0256, S-0215]. If that
includes the inactive ones, every stacked poison starts to count. Likely yes.

## Hypotheses

Dual wielding, each Viper Strike applies 2 poisons. The Bite and its serpent
add their own, the same in both runs (allow 2 to 8 poisons' worth).

- **H1** All convert: about 18 against 6 stacked poisons, so life drops 1.8 to
  2.5 times as fast in the variable run.
- **H0** Only the active one converts: the same rate in both runs, ratio 1.0.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life-bar loss per second after the Bite | Game Bar recording inside a `capture.ps1` session | `projects/burst-meter` |
| Number of strikes and whether the serpent appeared | the same recording | frames read by Claude |
| Gem and dagger text | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

One dual-dagger character, 100% chance to poison, no source of extra poison
limit, no Herald of Plague, no Plague Bearer, no flasks. Same boss with no
life regeneration, same area level, no other enemies. All strikes land within
one poison duration (4 s unmodified). The boss must survive the whole run.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0039-C` | 3 Viper Strikes, then 1 Viper's Bite | 5 |
| Variable | `T0039-V` | 9 Viper Strikes, then 1 Viper's Bite | 5 |

## Steps (owner)

1. Start the capture. Press Ctrl+C on Viper Strike, Viper's Bite and each dagger.
2. Walk up to the boss and use Viper Strike 3 times, then Viper's Bite once.
3. Stop attacking and stay near the boss for 6 seconds.
4. Wait until the poison has ended, then repeat steps 2 and 3 with 9 Viper Strikes.
5. Keep alternating 3 and 9 until you have done each five times.
6. Press Enter to stop the capture.

## Analysis (Claude)

1. Measure life-bar loss per second from 0.5 s after the last serpent hit, for 2 s.
2. Drop any run where the strike count is wrong, a strike missed, or the
   serpent appeared in one kind of run but not the other.
3. Ratio = mean variable rate / mean control rate.

## Pass/fail

- H1 if the ratio is 1.6 or more and every variable run beats every control run.
- H0 if the ratio is 1.25 or less.
- Otherwise inconclusive: repeat with 3 and 15 strikes and longer poison duration.

## Result

Not run.
