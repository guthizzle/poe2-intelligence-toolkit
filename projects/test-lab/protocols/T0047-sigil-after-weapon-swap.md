---
id: T-0047
title: Does Sigil of Power keep the staff's bonus after swapping back to the wand?
summary: Tooltip damage of a wand-set spell inside a Sigil placed from a Chiming Staff in weapon set 2.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: C-0104
best_answer: Yes (text). Lingering skill effects are tied to the weapon set that was active when they were made (keyword/shade).
---

## Question and best answer now

A Chiming Staff in weapon set 2 places the Sigil, then the character swaps to a wand. The Shade keyword says "Unlike most
lingering effects of Skills, Shades are not tied to the Weapon Set that is active when they are created", so a Sigil should
stay the staff's. Two guide sites play it that way. Likely, not measured.

## Hypotheses

- **H1** The buff stays at the staff's level: tooltip damage is 1 + 4 x the percentage on the Sigil's own tooltip (1.68 at 17%).
- **H0** The buff ends or drops at the swap: ratio 1.00, or 4 x the percentage at the level without the staff.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Damage of one wand-set spell in the skill panel | F8 screenshot | `testlab.py ocr --numbers` |
| Sigil percentage per stage, and its level | F8 screenshot of its tooltip on the staff set | `testlab.py ocr --numbers` |

## Fixed conditions

Hideout or an empty area, no flasks or charges, unchanged gear and passives, the same spell each time. Ctrl+C on the staff,
the wand and the spell gem at the start.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0047-C` | wand set, outside the Sigil | 3 |
| Variable | `T0047-V` | wand set, inside a 4-stage Sigil placed from the staff set | 3 |

## Steps (owner)

1. Ctrl+C the staff, the wand and the spell gem.
2. On the staff set, open the Sigil's tooltip and press F8.
3. On the wand set, open the spell's details in the skill panel and press F8 (control).
4. Press Sigil of Power, stand in it, and cast wand spells until its buff shows 4 stages.
5. Still on the wand set and inside the Sigil, open the same details and press F8 (variable).
6. Wait until the Sigil is gone. Repeat steps 3 to 5 twice more.

## Analysis (Claude)

1. `python testlab.py ocr --numbers` on each screenshot; divide each variable by its control.
2. Compare with 1 + 4 x the percentage read in step 2.

## Pass/fail

- H1 if all three ratios are within 3% of the staff-level prediction.
- H0 if all three are within 3% of 1.00 or of the prediction without the staff's levels.
- Inconclusive if the controls differ by more than 2%, or the panel doesn't show the buff: use hits on one enemy type instead.

## Result

Not run.
