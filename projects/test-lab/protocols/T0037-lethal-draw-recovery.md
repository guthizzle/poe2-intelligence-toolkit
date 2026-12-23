---
id: T-0037
title: Does increased Life Recovery from Flasks raise The Lethal Draw's added damage?
summary: Lethal Draw added phys with and without a flask-recovery belt, read from Spiral Volley tooltip screenshots.
game_version: 1.0.0c
status: parked
known_by: unverified
answers: research/raw/2026-12-21_overflowing-chalice-lethal-draw.md (338 vs 778 question)
best_answer: Probably not (inference). PoB uses the flask's own recovery (base, quality, local mods) and the mod says "Flask's Life Recovery amount"; no source settles it.
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

The Lethal Draw adds Physical damage equal to a % of "Flask's Life Recovery
amount" (stat `bow_attacks_deal_added_physical_damage_equal_to_x%_of_life_flask_recovery_amount`).
PoB (fe64d19f, CalcSetup.lua 1480) uses the flask item's own `lifeTotal`: base
x quality x local "increased Amount Recovered". It ignores character stats like
"increased Life Recovery from Flasks". On the Frenzy Spiral high-investment
loadout that is 920 x 1.23 x 2.49 x 12% = 338; if the tree's +100% counts too,
about 778 (inference). No game text, dev post or test found settles it, so the
best answer is PoB's reading, unverified.

## Hypotheses

- **H1 (local only)** The belt changes nothing: added damage with belt B = with belt A (ratio 1.00).
- **H2 (global counts)** Added damage scales by (1 + X + g) / (1 + X), where g is belt B's %
  and X the character's other increased Life Recovery from Flasks: about 1.3 for a
  30-40% belt and little tree recovery.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Spiral Volley physical damage range in its tooltip | 3 screenshots per condition (script) | `testlab.py ocr --numbers` on the tooltip box |
| Quiver, flask and belts as worn | Ctrl+C clipboard (script) | `testlab.py item` |

Added damage = tooltip with the flask (A or B) minus tooltip with the flask
removed (C). Ratio R = (B - C) / (A - C).

## Fixed conditions

Same character, skill gems, tree, weapon set and town. Only the belt changes
between A and B, and only the flask slot between B and C. Checked from the Ctrl+C copies.
Belt A: any belt without "Life Recovery from Flasks" (Mageblood is fine). Belt B: a
Rawhide Belt (its implicit is 30-40% increased Life Recovery from Flasks).

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | A1, A2 | plain belt, flask in | 2 x 3 shots |
| Variable | B1, B2 | Rawhide Belt, flask in | 2 x 3 shots |
| Baseline | C1 | Rawhide Belt, flask removed | 3 shots |

## Steps (owner)

1. Start T-0037 in the test pool app, then go to the game. It
   talks you through the rest (Ctrl+C on quiver, flask, belts; hover Spiral Volley when
   asked; swap belt; take the flask out and put it back).
2. Tell Claude when it says "All done".

## Analysis (Claude)

1. `python testlab.py item` on clipboard.jsonl's texts: check the quiver %, flask, and belt B's %.
2. `python testlab.py ocr --numbers` on the tooltip box of each shot; take the median per condition.
3. If A = C, the tooltip doesn't include the quiver's damage: the test can't answer, say so.
4. R = (B - C) / (A - C), with A and B the mean of their two runs.

## Pass/fail

- H1 if R is between 0.97 and 1.03 in both B runs.
- H2 if R is within 25% of (1 + X + g) / (1 + X) and above 1.10.
- Anything else: inconclusive, report the numbers.

## Result

Not run yet.
