---
id: T-0051
title: Do all Earthshatter pillars hit one boss, and are their explosions Empowered?
summary: Boss life lost when a warcry breaks the pillars of four slams, with and without Upheaval and Rakiata's Flow.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: G-earthshatter-pillars-one-target; Infernal Cry Earthshatter Gemling at 39.7M averaged (both yes), about 21M (one no) or 12M (both no)
best_answer: Yes to both, likely. Players describe overlapping explosions on one target, and the explosion is part of the slam attack the first cry Empowered.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Upheaval adds a second fissure for 20% less damage [gem/upheaval], and every fissure leaves a pillar that a warcry breaks
[gem/earthshatter]. Question 1: do both pillars of a slam explode onto the same boss? The explosion has a radius of 1 metre, so they must
land close together. Players' guides from 0.3 say they overlap on one target; nobody has measured it in 1.0.

Rakiata's Flow inverts elemental resistances only for Empowered hits [gem/rakiatas-flow]. Question 2: does an explosion count as Empowered
because its slam was? The game text doesn't say. It is a hit of the same skill, so likely, not tested.

## Hypotheses

E is the boss life lost when the second cry breaks the pillars. S is the average life lost to one of the four slams before it.

- **Question 1**, E with Upheaval divided by E without it (8 pillars against 4):
  - **H1** both pillars hit: 1.6, or 1.9 with the quality bonus of 6% more per pillar.
  - **H0** one of the two hits: 0.8 to 1.0.
- **Question 2**, how much of the slams' gain from Rakiata's Flow the explosions share: F = (E ratio - 1) / (S ratio - 1), each ratio
  being with Rakiata's Flow divided by without it. The slams are Empowered for certain, so they show what the support is worth on this boss.
  - **H1** the explosions are Empowered: F is 1.
  - **H0** they aren't: F is 0.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Both gems and the mace | Ctrl+C at the start | `testlab.py item` |
| Earthshatter's pillar limit, damage and critical hit chance in each run | app screenshot of the skill panel | `testlab.py ocr` |

## Fixed conditions

- One two hand mace, so a slam hits once. Earthshatter's limit is 8 pillars or more, and its quality is the same in all runs.
- Infernal Cry with Olroth's Conviction and Tireless: a unique boss alone counts for two attacks and Olroth's adds two, so all four slams
  are Empowered. Check: with Rakiata's Flow, the four slams take about the same life, apart from critical hits.
- No aftershock chance, no Rage, no life or mana flask, no ignite or other damage over time, and critical hit chance as low as it goes.
- The boss has 50% fire resistance or more (area level 64 and up), no energy shield, and stands still. A whole round takes 10 to 60% of
  its life, so use a weak mace: the finished build would kill it at once. Each round starts with the boss above 60%.
- Same spot, within 2 metres of the boss, cursor on the middle of its body. Nothing else is near, or the cry Empowers more attacks.
- The second cry comes within 8 seconds of the first slam, or pillars run out. The cry's cooldown must be 6 seconds or less, or one
  Endurance Charge must be ready to skip it.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0051-C` | Earthshatter with Upheaval and Rakiata's Flow | 12 |
| Variable 1 | `T0051-V1` | Upheaval taken out, its socket left empty | 12 |
| Variable 2 | `T0051-V2` | Upheaval back in, Rakiata's Flow taken out, its socket left empty | 12 |

## Steps (owner)

`app/pool/parked/T0051.txt`:

1. Copy the text of Earthshatter, Infernal Cry and the mace with Control C.
2. Socket Upheaval and Rakiata's Flow, open the skill panel on Earthshatter for the picture, and stand close to the boss.
3. Start the recording and wait for the beep. Use Infernal Cry, slam four times on the boss, use Infernal Cry again, then stop.
4. Do 12 rounds. If the boss dies, walks or a slam misses, repeat that round. Wait 9 seconds between rounds, so no pillar is left.
5. Take Upheaval out, take the picture again and do 12 rounds the same way.
6. Put Upheaval back, take Rakiata's Flow out, take the picture again and do 12 rounds the same way.

## Analysis (Claude)

1. Track the bar and find the drops. The first four are the slams, and all life lost within 0.6 s of the second cry's breaking is E.
2. Throw out a round with fewer than four slam drops, with a boss that walked or regained life, or that reached 0. Each run needs 9 good
   rounds.
3. Average E and S per run, then the two answers above. Give each a 90% range by resampling the rounds.
4. Question 2 needs S to fall by a quarter or more without Rakiata's Flow. If it doesn't, the boss's resistance is too low: pick another.
5. Second reading for question 1: count the separate drops at the second cry, if they come on different frames.

## Pass/fail

- **Question 1:** yes if the ratio is 1.4 or more and its range stays above 1.2. No if it is 1.2 or less and its range stays below 1.4.
- **Question 2:** yes if F is 0.7 or more and its range stays above 0.4. No if F is 0.3 or less and its range stays below 0.6.
- Both yes: the build keeps its 39.7M. One no: about 21M. Both no: about 12M, and it leaves the 20M list.
- Inconclusive otherwise: 12 more rounds for the runs concerned.

## Result

Not run.
