---
id: R-0730
title: Path of Building's hit for Herald of Ash's explosion
summary: PoB gives the explosion a hit from "Damage to Attacks" lines only; the weapon's own damage does nothing.
source_type: pob-data
source_url: pob:b949cfcb0cf9:src/Data/Skills/act_str.lua
retrieved: 2026-12-29
game_version: 1.0.1
captured_by: Claude
---

## Capture

PoB 0.28.0 run on a levelling slam character at levels 14, 41 and 62, explosion part, no damage supports. Average hit:

| Change | 14 | 41 | 62 |
|---|---|---|---|
| as worn | 29.6 | 67.7 | 36.2 |
| weapon's increased Physical Damage set to 0 | 29.6 | 67.7 | 36.2 |
| weapon with local "Adds 100 to 200 Fire Damage" | 29.6 | 67.7 | 36.2 |
| weapon with "Adds 100 to 200 Fire Damage to Attacks" | 134.6 | 571.7 | 540.2 |
| weapon with "Gain 30% of Damage as Extra Fire Damage" | 36.3 | 98.2 | 66.7 |
| every "Damage to Attacks" line removed | 0 | 0 | 0 |
| Fire Attunement linked | 35.2 | 80.3 | 48.8 |

One plain hit of the main skill in the same files: 307 (Rolling Slam, first slam), 5,000 and 14,884 (Sunder's wave).

## Capture notes

PoB opens the buff part, which shows 0; the explosion is its second part. PoB doesn't calculate the ignite from Overkill. A model, not the game.
