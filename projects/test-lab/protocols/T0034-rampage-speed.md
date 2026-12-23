---
id: T-0034
title: Is Rampage 1.49x run speed, does it stop on monsters, and how often does it slam?
summary: Ground scroll speed and slam sounds from Game Bar recordings of running versus Rampage, empty ground and through packs.
game_version: 1.0.0c
status: dropped
known_by: theoretical
answers: mechanics/map-speed
best_answer: "Speed ratio 1.49 (PoB data, 5.5 vs 3.7 base); passes through normal packs (inference from pushiness +15); slam rate follows attack speed, 0.74/s on the sampled Titan (PoB)"
---

## Question and best answer now

Rampage has a base speed of 55 units against the player's 37 and scales with
movement speed [R-0340], so it should travel 1.49 times as fast as running.
No text says it stops on enemies, and it gains pushiness, so it most likely
shoves through packs (inference). PoB gives its slam rate from attack speed.

## Hypotheses

- **A-H1** Rampage speed / run speed = 1.49. **A-H0** = 1.00 (no own base).
- **B-H1** speed through a pack is at least 90% of speed on empty ground.
  **B-H0** it is under 60% (stops on contact).
- **C-H1** slams per second equal the sheet attack rate at both movement
  speeds. **C-H0** slams rise in proportion to movement speed.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Ground scroll in pixels per frame | Game Bar recording (Win+Alt+R) | `testlab.py frames`, then OpenCV phase correlation on a ground patch |
| Slam times | the same recording's audio | onset detection on the audio track |
| Gem, boots, attack rate | Ctrl+C and F8 on the character and skill sheet | `testlab.py item`, `ocr` |

Hard data only: nothing is judged by eye.

## Fixed conditions

Same character, talisman, tree, area, zoom and direction of travel. No
flasks, Tailwind, Onslaught or other timed speed buffs. Stomping Ground and
Herald of Ash off. Any level works, because the speed test is a ratio.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0034-C` | running as a bear, empty ground | 3 |
| Speed | `T0034-V` | Rampage, same empty ground | 3 |
| Packs | `T0034-P` | Rampage through at least 5 packs, one with a rare | 3 |
| Boots off | `T0034-B` | Rampage, empty ground, boots removed | 3 |

## Steps (owner)

1. Start `start-test.cmd` with the run label. Ctrl+C over Rampage and the boots, then F8 on the character sheet.
2. Go to a cleared, straight stretch of a map. Press Win+Alt+R.
3. `T0034-C`: run in one straight line for 5 seconds.
4. `T0034-V`: Rampage along the same line for 3 seconds.
5. `T0034-B`: take the boots off and repeat step 4.
6. `T0034-P`: in an uncleared map, Rampage straight through packs.
7. Press Win+Alt+R, then Enter in the capture window.

## Analysis (Claude)

1. `python testlab.py frames <clip> --every 0.05 --out <dir>`.
2. Phase-correlate a 400x300 ground patch away from the character between
   consecutive frames; median pixels per second is the speed.
3. In the pack runs, mark contact when a monster life bar overlaps the
   character box, and compare speed there with speed between packs.
4. Count audio onsets above the run's noise floor per second of Rampage.

## Pass/fail

- A-H1 if V/C is 1.40 to 1.58 in every repeat; A-H0 if 0.95 to 1.05.
- B-H1 if contact speed is at least 90% of empty speed; B-H0 if under 60%.
  Between them, use the measured time lost per pack in mechanics/map-speed.
- C-H1 if the V and B slam rates agree within 10%; C-H0 if their ratio is
  within 10% of the speed ratio.
- Inconclusive if control repeats spread more than 5%: rerun on flatter ground.

## Result

Dropped 2026-12-21: Rampage was dropped for its boss time and Rage stops (R-0341), so
its exact running speed no longer changes the answer.
