---
id: T-0052
title: Does each extra copy of a curse set off its own Doom Blast?
summary: Boss life lost per curse cast with Imminent Doom, alone, with Spell Echo, with a Kulemak's Dominion offering and with side areas.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Doom Blast Stormweaver at 21.6M averaged (offering copies count), 22.5M (side areas count), 26.7M (both) or 12.3M (neither)
best_answer: Yes, likely. Casting the same curse again sets off a Doom Blast each time, and the texts of Kulemak's Dominion and Mystic Avalanche say the spell also affects the extra areas.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Imminent Doom triggers Doom Blast when its curse is removed, and casting the curse again on the same target removes the first one
[skills/imminent-doom-and-traps]. Spell Echo casts it again. Kulemak's Dominion says "Spells you cast which affect an area around you or
a targeted location also affect an area around Supported Offerings" [gem/kulemaks-dominion]. Nobody has published whether a curse laid
twice in one cast counts as removed. For Spell Cascade and Comet the side hits are confirmed on one boss (C-0002). Likely, not tested.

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

Variable 1 must pass for the build to work at all. Then variable 2 or variable 3 is enough for 20M. Neither: 12.3M, off the list.

## Result

Not run.
