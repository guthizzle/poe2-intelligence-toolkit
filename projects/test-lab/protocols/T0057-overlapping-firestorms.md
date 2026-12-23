---
id: T-0057
title: Do overlapping Firestorms share one hit limit on a boss?
summary: Seconds between hits on one boss under one Firestorm and under three, read from the boss life bar.
game_version: 1.0.0c
status: parked
known_by: unverified
answers: Overlapping Firestorms Stormweaver, about 27M in PoB if each of four storms has its own limit, 9M to 11M if they share it
best_answer: Each storm probably has its own limit, at about 55% confidence. No source says so. Plan builds on the shared limit until this is run.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Firestorm "Can Hit each enemy only once every 0.15 seconds" [gem/firestorm]. The limit of one storm can be raised, for example by
Multiplying Squalls [D-ascendancies/stormweaver]. No game text, patch note or player report found says whether several storms share
the 0.15 seconds.

- **For a limit per storm:** where a skill shares its limit between copies, its text says which copies: "Projectiles fired at the same
  time can Hit the same target no more than once per second" [gem/spark], and the same for Twister. Firestorm's text names no sharing.
- **For a shared limit:** the line speaks of the skill, not of each storm. Overlapping gas clouds were changed in 1.0.0 to hit once (C-0041),
  though that covers explosions at the same moment.
- Path of Building applies the limit to one storm and leaves the number of storms to the user, so it says nothing either way.

Best answer: per storm, about 55% sure. That is too weak to build on, so use the shared figure.

## Hypotheses

G is the share of gaps between two hits that are shorter than 0.12 seconds, with three storms on the boss.

- **H1** Each storm has its own limit: hits of different storms fall close together, and G is about 25% or more (estimate from one impact
  every 0.2 seconds per storm).
- **H0** One limit for all: no gap is shorter than 0.15 seconds, so G is 0% apart from reading errors.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 60 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Firestorm's level and hit limit | Ctrl+C on the gem | the app's clipboard log |

## Fixed conditions

- Firestorm without any Infusion, so only fire bolts fall. Cold and lightning bolts could have limits of their own.
- The same character and gear in both runs. Only the number of casts changes.
- No other damage: no Ignite if it can be avoided, no triggers, no minions. A smooth drain is not counted as a hit.
- One large boss without energy shield that stands still. One bolt takes 0.3% or more of its life.
- Firestorm's cast time is 1.6 seconds or less, so three storms overlap for 2 seconds or more of their 6.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0057-C` | one storm | 10 |
| Variable | `T0057-V` | three storms on the same spot | 10 |

## Steps (owner)

`app/pool/parked/T0057.txt`:

1. Stand near the boss with no storm active.
2. Start the recording, wait for the beep, cast Firestorm once on the boss, and do nothing until it ends (10 seconds).
3. Do 10 takes, then 10 takes with three casts in a row on the same spot.

## Analysis (Claude)

1. Track the bar and list the time of every sudden drop. For the variable run, use only the time in which all three storms are active.
2. Throw out takes in which the boss moved. Each run needs 8 good takes, and the variable run 60 gaps or more.
3. Compute G for both runs, with a 90% range by resampling the takes.
4. Second reading: boss life lost per second with three storms, divided by one storm.

## Pass/fail

First check the instrument: the control's G must be 3% or less. If it is higher, the bar can't show single hits and the test is void.

- **H1** if the variable run's G is 15% or more and its range stays above 8%.
- **H0** if G is 3% or less and the boss was hit 3 times a second or more.
- Inconclusive otherwise: 10 more takes.

H1: the build is worth making at about 27M. H0: it stays dropped.

## Result

Not run.
