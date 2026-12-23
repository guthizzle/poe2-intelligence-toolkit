---
id: R-0326
title: "PoB: The Lethal Draw's flask-charge Added damage is assumed always on"
summary: Lethal Draw's flask-charge Added phys is 69% of Frenzy Spiral endgame PoB DPS; charges sustain ~5% of attacks.
source_type: pob-data
source_url: "PoB PoE2 fe64d19f, headless, Frenzy Spiral - dev.xml Endgame loadout"
retrieved: 2026-12-21
game_version: 1.0.0c
captured_by: thread "Build the Frenzy Spiral Deadeye"
confidence: likely
---

## Capture

Headless PoB (fe64d19f), Frenzy Spiral Deadeye endgame loadout, level 96,
config: enemyDistance 50, no assumed ignite/bleed, Called Shots forced.

- Quiver: The Lethal Draw (ladder copy). Line: "Bow Attacks consume 12% of
  your maximum Life Flask Charges if possible to deal added Physical damage
  equal to 12% of Flask's Life Recovery amount" (harness data/uniques lists
  the base roll as 10% consume, 5-10% of recovery).
- PoB DPS with the line: 7.86M. With the line removed: 2.46M. The line is
  69% of the PoB number. PoB applies it to every attack: it does not track
  flask charges.
- Life flask on the build: 75 max charges. Spiral Volley at about 1.6
  attacks/s spends 12% x 75 = 9 charges per attack, so it needs about 14.4
  charges/s.
- Charge income while bossing: Alchemist's Boon at gem level 19-20 gives
  39-40 flask charges per minute, plus about 0.3/min per quality point,
  so about 45/min (0.75/s). Kills refill flasks by monster Power
  (mechanics/flasks-charms, S-0043), which is near zero on a single boss.
- Uptime estimate: 0.75 / 14.4 = about 5% of attacks. Modelled in PoB as
  "0.6% of Flask's Life Recovery": endgame 2.92M.
- Best rare quiver from the optimiser (Visceral Quiver: +16-27 phys, 15%
  attack speed, +1 projectile skill levels, 43% bow damage, added
  lightning, +32 Dex): 3.50M, so a rare quiver beats Lethal Draw at real
  uptime. After a tree-weights pass: 3.56M (Full DPS 3.67M).

## Inference

The uptime figure is inferred from game text and gem numbers, not measured
in game. In-game check: on a single-target dummy-like boss with no kills,
record flask charges (F8 screenshot every 2 s) while attacking for 20 s;
hypothesis A (PoB) charges never limit, hypothesis B charges stay near 0
after the first 8 attacks. Threshold: mean charges < 9 after 10 s means B.
