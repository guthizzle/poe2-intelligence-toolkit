---
id: T-0050
title: Do Fangs of Agnar's Ice Crystals aggravate the bleed its own slam just left?
summary: Boss life lost to bleeding after one Fangs of Agnar, per life lost to the hit, with and without The Smiling Knight.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: G-aggravate-own-bleed; Fangs of Agnar bleed Titan at 20 to 21M averaged (they do) or 16M (they don't)
best_answer: Yes, likely. The slam destroys the crystals, their explosions are separate attack hits, and a critical hit aggravates every bleed already on the target.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

The Smiling Knight reads "Aggravate Bleeding on targets you Critically Hit with Attacks". A hit doesn't aggravate the bleed it leaves
itself (a player's post, forum thread 3532423, and aggravating "will have no effect on new Bleeding Debuffs applied afterwards"
[keyword/aggravated-bleeding]). Fangs of Agnar's slam destroys its own Ice Crystals, which explode [gem/fangs-of-agnar]. If they
explode after the slam's bleed is on, their critical hits double it. Likely, not tested.

## Hypotheses

R is the life lost to bleeding from 0.7 to 3.7 seconds after the slam, divided by the life the slam and its crystals take. Q is the
average R with The Smiling Knight divided by the average R without it. p is the skill's critical hit chance.

- **H1** The crystals aggravate it: Q is at least 1 + p, so 1.6 or more at 60%.
- **H0** They don't: Q is 1.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Agnar and both helmets | Ctrl+C at the start | `testlab.py item` |
| Critical hit chance and damage bonus of Fangs, with each helmet | app screenshot of the skill panel | `testlab.py ocr` |

## Fixed conditions

- Critical hit chance of Fangs at 60% or more with either helmet. No other source of Aggravated Bleeding, and no Sniper's Mark.
- No ignite, poison or other damage over time. Agnar makes Fangs always inflict Bleeding, so no other bleed source is needed.
- The other helmet changes no damage, critical hit or bleeding stat.
- One boss without energy shield that stands still: a moving target takes the doubled bleed anyway. One use takes 2% or more of its life.
- From 3 to 4 metres: inside the slam (5 metres) and outside the two swings (2.5 metres). From closer, the slam's own critical hit
  could aggravate a bleed the swings left, which is another question.
- One use a take, then no attack for 9 seconds, so no bleed is left from the take before.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0050-C` | the other helmet | 20 |
| Variable | `T0050-V1` | The Smiling Knight | 20 |

## Steps (owner)

`app/pool/parked/T0050.txt`:

1. Copy the text of Agnar, The Smiling Knight and the other helmet with Control C.
2. Wear the other helmet, open the skill panel on Fangs for the picture, and stand about two steps from the boss.
3. Start the recording, wait for the beep, use Fangs of Agnar once, and don't attack or move until it ends (10 seconds).
4. Do 20 takes. If the boss dies or walks, repeat that take.
5. Wear The Smiling Knight, take the picture again and do 20 more takes the same way.

## Analysis (Claude)

1. Track the bar. The hit is every drop within 0.3 s of the biggest one. The bleed is the slope from 0.7 to 3.7 s after it.
2. Throw out a take with a drop more than 0.3 s before the slam (a swing hit), with a later drop, or in which the boss walked.
   The run needs 15 good takes on each side.
3. R per take, then the average R of each run, and Q. Give Q a 90% range by resampling the takes.
4. Second reading: with The Smiling Knight, R should fall in two groups, one at twice the other, with about p of the takes in the
   high one. The slam's own critical hits blur this, so Q decides.

## Pass/fail

- **H1** if Q is 1.4 or more and its range stays above 1.15. The build keeps its 20 to 21M.
- **H0** if Q is 1.15 or less and its range stays below 1.4. The build averages 16M and leaves the 20M list.
- Inconclusive otherwise: 20 more takes a side.

## Result

Not run.
