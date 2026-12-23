---
id: T-0032
title: How much Toughness do Delirium, an Overseer Tablet and map curses give a map boss?
summary: Boss life-bar % per fixed hit, same map and boss, with and without Delirium / Overseer; curse values from tooltips.
game_version: 1.0.0c
status: parked
known_by: unverified
answers: S-0239 gaps; endgame/juiced-map-boss open inputs (delirium_toughness_per_100, powerful_boss_bonus, curses)
best_answer: Delirium +0.5 Toughness per 100% deliriousness (x1.5 at 100%, x2 at 200%); Overseer unknown, modelled as 0; curses unknown (S-0239, inference from R-0287/R-0289)
---

> Parked 2026-12-22 (owner: most of these do not matter enough to run). The best
> answer below stands; run it only if the owner picks the build it decides.

## Question and best answer now

Delirium's scaling is server side. Best evidence (S-0239): a pre-0.5 player measured x2
Toughness at 100% delirious, and 0.5.3 halved fog scaling (official), so the model uses +0.5 per
100%: a 100% delirious map boss takes 1/1.5 = 67% damage. Map bosses in Delirium are "always
100% delirious" (0.5.0 notes, S-0241) even when the fog map is higher, so a Trial of Madness map at 200% may
still give the boss 100%. The Overseer Tablet's "empowered" boss has no client numbers (modelled
as no extra Toughness). Map curse strength is unknown. `tools/juice_boss.py` uses these defaults.

## Hypotheses

Measured: R = (% of boss life removed per hit, control) / (same, variable). R is the boss's
extra Toughness factor, since its life does not change between runs.

- **A, Delirium 100%**: H1 R = 1.50 (model); H0 R = 2.00 (pre-0.5, not halved); H2 R = 5.0 (PoB).
- **A2, Trial of Madness map at 200%**: H1 R = 2.00 (boss follows the map); H0 R = 1.50 (boss stays at 100%).
- **A3, three Delirium Tablets vs one** (0.5.3: "When using three Delirium Tablets the scaling will be at its previous value", S-0241): H1 R3 = 1.33 (model: x2.0 vs x1.5 at 100%); H0 R3 = 1.00 (tablet count doesn't reach the boss).
- **B, Overseer Tablet**: H1 R = 1.00 (no toughness, only loot); H0 R ≥ 1.15.
- **C, curses**: read values, no hypothesis on numbers.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar fill per hit | capture.ps1 region `boss_bar` at 30 fps (calibrated by T-0001) | `testlab.py track --region boss_bar` then `steps` (one step per hit) |
| The hit used | Ctrl+C on the skill gem, PoB average hit of the same skill with crit off | `item`; PoB export |
| Deliriousness | F8 of the Delirium bar / atlas fog value when the boss fight starts | `ocr --numbers` |
| Curse values | F8 while hovering the curse debuff icon | `ocr` |

Hard data only: steps on the life-bar series, nothing by eye.

## Fixed conditions

Same character, gear, gems, tree, flasks unused, no curses or exposure of your own, a skill that
hits once per use (crits are dropped in the analysis) and has no damage-over-time, no shock/chill. The
same map (same map boss) for control and variable, same waystone tier, waystone with **no**
modifiers except where a run needs one (the Delirium Tablet slot needs 1 waystone mod: use
"of Sleet", which changes no boss stat, in both runs). Same atlas tree. Solo.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0032-C` | of Sleet waystone, no tablet | 2 bosses, ≥ 10 hits each |
| Variable A | `T0032-D` | + one Delirium Tablet (walk into the mirror, stay in fog to the boss) | 2 bosses |
| Variable A2 | `T0032-T` | Trial of Madness fog map at ≥ 180% deliriousness, of Sleet, no tablet | 1 boss |
| Variable A3 | `T0032-D1`, `T0032-D3` | 6-mod waystone with no boss-toughness lines (Precise, Venomous, Fleeting / of Sleet, of Drought, of Fatigue); D1: one Delirium Tablet; D3: three. No Challenger's on any tablet | 2 bosses each |
| Variable B | `T0032-O` | + one Overseer Tablet, no Delirium | 2 bosses |
| C | `T0032-X` | an "of Erosion", then "of Enfeebling", then "of Slowing" waystone (any map) | 1 each |

## Steps (owner)

1. Start capture `-Fps 30`, label `T0032`. Ctrl+C the skill gem you will hit with.
2. Control: run the chosen map with the of Sleet waystone. At the boss, F8 once, then hit it
   with single casts of that skill, at least 10, one every second or so, nothing else.
   Kill it any way after that. Do this on 2 maps of the same name.
3. Variable A: same map name, same waystone mod, add one Delirium Tablet. Enter the mirror,
   stay in the fog to the boss. F8 the Delirium bar at the boss. Same 10+ single hits. Twice.
4. Variable A2: in a Trial of Madness fog map showing 180%+, same map name if you can; F8 the
   deliriousness, same 10+ hits.
5. Variable A3: same map name, the 6-mod waystone above. D1 with one Delirium Tablet, D3 with
   three (no Challenger's prefix on any). Enter the mirror, F8 the Delirium bar at the boss, same
   10+ hits. Twice each.
6. Variable B: same map name, of Sleet, one Overseer Tablet, no Delirium. Same 10+ hits. Twice.
7. C: in any map with each curse mod, wait for the curse, hover the debuff icon, F8. Once per mod.
8. Stop capture.

## Analysis (Claude)

1. `python testlab.py track <run> --region boss_bar --out <run>.csv`, then `steps` to get the
   fill drop per hit; drop hits that crit-flashed or overlapped another source.
2. Per run: median drop per hit d. R = d_control / d_variable, with the spread of both.
3. A2: same against control; also OCR the deliriousness from the F8.
4. C: `ocr` the tooltips; write the values into `tools/juice_boss.py` debuffs and R-raw.
5. Land the numbers raw (source_type in-game), update S-0239, endgame/juiced-map-boss and the
   preset defaults in `tools/juice_boss.py`.

## Pass/fail

- A: H1 if R is 1.35-1.65; H0 if 1.8-2.2; H2 if over 4. Otherwise report R as the new value.
- A2: H1 if R is 1.8-2.2 and H0 if 1.35-1.65 (scaled by the measured deliriousness if not 200%).
- A3: R3 = d_D1 / d_D3 (same bar fill basis). H1 if 1.23-1.43; H0 if 0.95-1.05; else report R3.
- B: H1 if R is 0.95-1.05; H0 if R ≥ 1.15; between: rerun with 20+ hits.
- Inconclusive if the control's per-hit spread is over 10%: use a slower, bigger single hit.

## Result

Not run yet.
