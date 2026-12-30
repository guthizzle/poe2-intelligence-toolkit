---
id: T-0063
title: Does Agility from Surefooted Sigil count as having Sprinted Recently for Thunderous Impact?
summary: Boss life lost to one leap with Thunderstep, with and without Surefooted Sigil, and after a real sprint.
game_version: 1.0.1
status: parked
known_by: unverified
answers: unique/surefooted-sigil and unique/thunderstep, how many strikes one landing makes
best_answer: Yes, by inference from the words "the benefits of Sprinting", about 70% sure. Top players wear the pair, which fits but proves nothing.
---

## Question and best answer now

Thunderous Impact makes additional Aftershocks "if you've Sprinted Recently" [gem/thunderous-impact], within the past 4 seconds [keyword/recently].
Surefooted Sigil gives Agility at each landing [unique/surefooted-sigil], "the benefits of Sprinting while active", until you move 6 metres
[keyword/agility]. It doesn't say that you have sprinted. Best answer: it counts, about 70% sure. If it doesn't, a landing strikes once.

Agility comes when you land, so the first landing may be too early for it. That is why the second leap of each take is the one measured.

## Hypotheses

- **H1** Agility counts: a leap with the amulet takes at least 2 times the boss life of a leap without it (one strike and one or more Aftershocks).
- **H0** It doesn't: the ratio is 1.0.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life lost to the second leap | screen recording of the boss life bar at 20 fps | `testlab.py track`, then the drop from before the landing to 2 s after it |
| Number of separate drops after the landing | the same recording | the same track |
| Boots, amulets and gem | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- Same character, passives, weapon, Leap Slam gem and Thunderstep (same item level) in every take. Only the amulet changes.
- The other amulet has no level to skills and no damage, and Surefooted Sigil has no "+1 to Level of all Skills": both checked in the Ctrl+C copies.
- No Berserk, Herald, Rage support, charge or timed buff. Leap Slam has no supports. 10 seconds of standing still before each take, so nothing is left from the last one.
- No sprinting in the control and in the variable takes: tap the dodge key, never hold it, and walk between takes.
- One unique boss that stands still and loses 1% to 15% of its life to a leap. Its life bar is on screen all the time. Same boss for all takes.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0063-C` | other amulet, no sprint | 6 |
| Variable | `T0063-V` | Surefooted Sigil, no sprint | 6 |
| Known yes | `T0063-S` | other amulet, sprint for 1 second straight before the first leap | 6 |

`T0063-S` shows what a real sprint does, so a ratio near 1 in `T0063-V` can't be a fault of the setup.

## Steps (owner)

1. Copy the boots, both amulets and Leap Slam with Ctrl+C.
2. Wear the other amulet. Stand still beside the boss for 10 seconds.
3. Start the recording. Leap on the boss, wait 1 second, leap on it again, then stand still for 3 seconds. Stop. Do 6 takes.
4. Same amulet: sprint at the boss for 1 second, then do step 3's two leaps. Do 6 takes.
5. Wear Surefooted Sigil and do 6 takes as in step 3.

## Analysis (Claude)

1. `python testlab.py track <run> --region boss --out <run>.csv` for every take.
2. Life lost to the second leap, as a share of the bar. Leave out a take in which the boss moved out of the landing or became immune.
3. Ratio V = median of `T0063-V` / median of `T0063-C`, and ratio S = median of `T0063-S` / median of `T0063-C`, each with a 90% range by resampling.
4. Shock from the first leap is in all three alike, and hits vary widely, so six takes each.

## Pass/fail

- Valid only if ratio S is 1.6 or more with its whole range above 1.3. If not, void: the setup can't show Aftershocks.
- H1 if ratio V is 1.6 or more, its whole range above 1.3, and at least 80% of ratio S.
- H0 if the whole range of ratio V is under 1.3.
- Anything between: inconclusive. Do 6 more takes of each.

## Result

Not run.
