---
id: T-0052
title: Does each extra copy of a curse set off its own Doom Blast?
summary: Boss life lost per curse cast with Imminent Doom, alone, with Spell Echo, with a Kulemak's Dominion offering and with side areas.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Doom Blast Stormweaver, 29M averaged on a juiced boss if both kinds of extra copy count, about 15M if neither does, nothing at all if recasting a curse sets off no blast
best_answer: Yes, likely. Recasting the curse sets off a Doom Blast each time (about 85% sure), and the extra areas do too (about 70% sure), but nobody has counted blasts.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Imminent Doom triggers Doom Blast when its curse is removed, and casting the curse again on the same target removes the first one
[skills/imminent-doom-and-traps]. Spell Echo casts it again. Kulemak's Dominion says "Spells you cast which affect an area around you or
a targeted location also affect an area around Supported Offerings" [gem/kulemaks-dominion]. Nobody has published whether a curse laid
twice in one cast counts as removed. Spell Cascade's side Comets can hit one large boss (C-0002, likely). Likely, not tested.

How sure, as an estimate: about 85% that a recast sets off a blast, because the library page and several player reports describe the
skill that way. About 70% that the extra copies do: their texts say "also affect an area", and two guides from patch 0.5 rely on
overlapping Spell Cascade areas, but only on large bosses. On normal-sized bosses the library page counts one blast for cascades, on large ones up to three.

## Hypotheses

L is the boss life lost to one cast on a boss that already has the curse. Q is the average L of a variable run divided by the control's.

- **H1** The extra copy sets off its own blast: Q is 2.
- **H0** It doesn't: Q is 1.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Doom Blast's damage in each setup | app screenshot of the skill panel | `testlab.py ocr` |

## Fixed conditions

- Elemental Weakness with Imminent Doom, and no other curse, no Doedre's Undoing, no Shock, no minion that fights.
- The same gear in every run. Doom Blast's own damage may change with a support: divide L by the damage in the panel.
- One large boss without energy shield that stands still. One cast takes 1% or more of its life.
- The skeleton for the offering stands beside the boss, so both areas cover it. Skeletal Warriors hit weakly: remove their weapon
  damage by testing on a boss they take less than 0.1% from in 5 seconds.
- Casts are 3 seconds apart, longer than Doom Blast's 0.4 s delay and shorter than the curse.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0052-C` | Imminent Doom only | 10 |
| Variable 1 | `T0052-V1` | Spell Echo added | 10 |
| Variable 2 | `T0052-V2` | Soul Offering with Kulemak's Dominion standing beside the boss | 10 |
| Variable 3 | `T0052-V3` | Mystic Avalanche anointed, or Spell Cascade added | 10 |

## Steps (owner)

`app/pool/parked/T0052.txt`:

1. Curse the boss once and wait two seconds.
2. Start the recording, wait for the beep, cast Elemental Weakness on the boss once, and do nothing until it ends (4 seconds).
3. Do 10 takes, then the same with each change. If the offering breaks, place it again before the next take.

## Analysis (Claude)

1. Track the bar. L is every drop from the cast to 2 seconds after it, divided by Doom Blast's panel damage of that run.
2. Throw out takes with a drop before the cast, or in which the boss moved. Each run needs 8 good takes.
3. Q for each variable run, with a 90% range by resampling the takes. Count the separate drops as a second reading.

## Pass/fail

For each variable run on its own:

- **H1** if Q is 1.7 or more and its range stays above 1.4.
- **H0** if Q is 1.3 or less and its range stays below 1.6.
- Inconclusive otherwise: 10 more takes.

Variable 1 must pass for the build to work at all. Then variable 2 or variable 3 is enough for 20M. Neither: about 15M, off the list.

## Result

Not run.
