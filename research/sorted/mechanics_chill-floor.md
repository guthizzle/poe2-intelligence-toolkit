---
id: S-0216
title: Chill magnitude formula and the 30% floor in 1.0
summary: Chill = 100 x cold damage / ailment threshold x magnitude mods; under 30% is ignored; 30% needs 30% of threshold.
domain: mechanics
from: [R-0230, R-0231, R-0232, R-0234]
game_version: 1.0.0
status: curated
---

## Claims

- Glossary: chill magnitude depends on chilling damage relative to the Elemental Ailment Threshold, "with a minimum of 30% and a default maximum of 50%"; "Chills smaller than 30% will be ignored, so small Hits can fail to Chill" (1.0.0) [R-0231]
- Client constants: ChillEffectMultiplier 100, ChillMaxEffect 50; no chill-minimum constant exists in GameConstants (1.0.0) [R-0230]
- PoB: magnitude = 100 x (unmitigated cold damage / threshold) x chill magnitude modifier, i.e. linear; minimum 30, max 50 (1.0.0) [R-0232]
- So with no chill magnitude modifiers a hit must deal cold damage of at least 30% of the target's ailment threshold to chill (30%), and 50% of threshold reaches the 50% cap; with X% increased chill magnitude the floor is reached at 30% / (1 + X/100) of threshold (derived from R-0230 and R-0232)
- Mobalytics: "Any Chill with less than 30% Magnitude inflicted on a target is discarded" (1.0.0) [R-0234]

## Conflicts

- PoB flags a hit as chilling once cold damage exceeds threshold / 100 (1% of threshold) [R-0232] vs the glossary: chills under 30% are ignored [R-0231]. The client text describes game behaviour; PoB's flag is a model shortcut.

## Gaps

- Linearity of the formula comes from PoB plus the constant name, not from client text; one in-game check would confirm it.
