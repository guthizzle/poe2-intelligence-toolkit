---
id: T-0046
title: Do extra Aftershocks repeat Earthquake's delayed eruption, or its first hit?
summary: Boss life lost by Earthquake's eruption against its impact, with a plain mace and with Hrimnor's Hymn (one guaranteed extra Aftershock).
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Earthquake Gemling at 32.0M Full DPS (the eruption repeats) or about half (it doesn't)
best_answer: The eruption repeats, the impact doesn't. PoB's author built it so (PR 2535) and quotes no in-game test for this part.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Earthquake hits on impact and leaves Jagged Ground, which "erupts in a powerful Aftershock" after 4 seconds [gem/earthquake].
Aftershock chance adds more Aftershocks to slams [keyword/aftershocks, keyword/surpassing-chance]. The game's text doesn't say
which part of Earthquake gets them. PoB 0.27.0 gives them to the eruption only [C-0095]. Not tested.

## Hypotheses

Hrimnor's Hymn makes "Slam Skills you use yourself cause an additional Aftershock" [unique/hrimnors-hymn], so nothing is left to
chance. R is the life the eruption takes divided by the life the impact takes, in one take. It cancels the maces' different damage.

- **H1** The eruption repeats: R with the Hymn is 2 times R with the plain mace.
- **H0** The impact repeats: R with the Hymn is 0.5 times R with the plain mace.
- **HN** Neither repeats, or both do: R is the same (1 time).

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Gem and both maces | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- One character, no passive, support, rune or other item that names Aftershocks, and no damage over time (no bleeding, ignite or poison).
- Earthquake with no supports: one two-handed mace, no second weapon.
- The plain mace is an Oak Greathammer without an Aftershock line: the same base as the Hymn.
- One boss that stands still and dies in 10 to 40 slams, so one slam moves its bar by 2% or more. Same boss for every take.
- One slam a take, then no attack for 7 seconds.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0046-C` | plain Oak Greathammer | 8 |
| Variable | `T0046-V1` | Hrimnor's Hymn | 8 |

## Steps (owner)

`app/pool/parked/T0046.txt`:

1. Copy the text of Earthquake, the plain mace and Hrimnor's Hymn with Control C.
2. Equip the plain mace and stand next to the boss.
3. Start the recording, wait for the beep, slam once, and stay next to the boss without attacking until it ends (7 seconds).
4. Do 8 takes. If the boss dies or walks off, repeat that take.
5. Equip Hrimnor's Hymn and do 8 more takes the same way.

## Analysis (Claude)

1. Track the bar and list every drop with its time after the first drop.
2. Impact = life lost from 0 to 3.4 s. Eruption = life lost from 3.4 to 6.5 s. R = eruption / impact.
3. Throw out a take with no drop from 3.4 to 6.5 s (the boss left the patch), and repeat it if fewer than 6 takes are left in a run.
4. Take the median R of each run (a critical hit moves single takes) and divide: Q = R with the Hymn / R with the plain mace.
5. Second reading: count the separate drops in each window. H1 shows two after 3.4 s, H0 two before it.

## Pass/fail

- **H1** if Q is 1.5 or more. The build keeps its 32.0M.
- **H0** if Q is 0.67 or less. The extra Aftershocks move to the impact, and the build is worked out again.
- **HN** if Q is from 0.8 to 1.25. The drop counts say whether neither or both repeat.
- Inconclusive between those bands, if the drop counts disagree with Q, or if a run's middle half of R spreads by more than 40% of its
  median: 16 takes a run.

## Result

Not run.
