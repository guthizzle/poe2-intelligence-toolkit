---
id: T-0048
title: Does "the final bolt inflicts Bleeding" work on every Plasma Blast shot?
summary: Boss life lost in the 9 s after one Plasma Blast shot, with and without the final-bolt Bleeding craft on the crossbow.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: any one-bolt crossbow skill with the craft. The Plasma Blast Gemling no longer needs it, since it loads two bolts (2026-12-23)
best_answer: Yes, likely. The only bolt of a one-bolt clip is also its final bolt, and nothing in the game's text excludes it. Nobody has shown it in game.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

The craft reads "The final bolt of Crossbow Attacks inflicts Bleeding on Hit" (mod `ConquerorsCrossbowLastBoltBleeds1`, stat
`crossbow_final_bolt_inflicts_bleed`, a plain yes or no with no condition on the clip's size). Plasma Blast has "1 Bolt loaded per
clip" [gem/plasma-blast], and a crossbow reloads "once you have run out of bolts to fire" [keyword/crossbow-reloading], so each
shot is the one that empties the clip. PoB 0.27.0 leaves the line out, so its source says nothing. Two web searches and two forum
threads about Plasma Blast's bolt count (2026-12-23) had nothing on it. Likely yes, by the text alone.

## Hypotheses

R is the life the boss loses from 0.5 to 9 seconds after the shot lands, divided by the life the shot itself takes.

- **H1** Every shot bleeds. Bleeding is 30% of the hit's physical damage a second for 8 s [keyword/bleeding], and 20% of Plasma
  Blast's damage stays physical, so R is about 0.5 (more against armour or high lightning resistance, less with added elemental damage).
- **H0** A one-bolt clip doesn't count. R is 0, as with the plain crossbow.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Bleeding icon under the bar | the same recording | Claude, from saved frames, as a second reading |
| Gem and both crossbows | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- Plasma Blast with no supports. No other source of Bleeding, Ignite or Poison, and no Crimson Assault.
- Neither crossbow loads an additional bolt: with two bolts in the clip the test asks another question.
- One boss that stands still and dies in 10 to 40 shots, so one shot moves its bar by 2% or more. Same boss for every take.
- One shot a take, then no attack until the recording ends.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0048-C` | crossbow without the craft | 5 |
| Variable | `T0048-V1` | crossbow with the craft | 5 |

## Steps (owner)

`app/pool/parked/T0048.txt`:

1. Copy the text of Plasma Blast and both crossbows with Control C.
2. Equip the crossbow without the craft and stand where the shot hits the boss.
3. Start the recording, wait for the beep, fire once, and don't attack until it ends (11 seconds).
4. Do 5 takes. If the shot misses, repeat that take.
5. Equip the crossbow with the craft and do 5 more takes the same way.

## Analysis (Claude)

1. Track the bar. The hit is the first drop; the tail is everything lost from 0.5 to 9 s after it. R = tail / hit.
2. Throw out takes with no drop, or with a second sudden drop (another hit).
3. Save one frame 2 s after each hit and note whether the Bleeding icon is there.

## Pass/fail

- **H1** if at least 4 of 5 craft takes have R of 0.15 or more and the icon, and no control take has either.
- **H0** if no craft take has R above 0.05 or the icon.
- Inconclusive if 1 to 3 craft takes bleed, or a control take does: check the gear for another source and do 10 takes each.

## Result

Not run.
