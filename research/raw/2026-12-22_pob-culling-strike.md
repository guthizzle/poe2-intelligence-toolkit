---
id: R-0596
title: Culling Strike in Path of Building 0.27.0
summary: PoB 0.27.0: where Culling Strike shows (Calcs tab, Other Effects), how it is worked out, and seven headless checks.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/CalcSections.lua
retrieved: 2026-12-22
game_version: 1.0.0
captured_by: Audit the PoE2 knowledge store (thread session)
---

## Capture

Source, at the pinned commit:

- `Modules/CalcSections.lua:1611` starts the Calcs tab box labelled "Other Effects". Line 1666 is its row "Culling
  Strike", format `CullPercent` to two decimals and a percent sign, with the breakdown `CullingStrike` on hover. The row
  is shown only when `CullPercent` exists.
- `Data/Misc.lua:114-117`: thresholds Normal 35, Magic 20, Rare 10, Unique 5.
- `Modules/CalcOffence.lua:4345-4358`: threshold times increased Culling Strike Threshold. When only Critical Hits cull,
  the figure is threshold x (1 - (1 - crit chance)^hits per second). The damage multiplier is 100 / (100 - cull percent).
- `Modules/BuildDisplayStats.lua:97`: the left sidebar shows "Culling DPS" when it is above 0.
- `Data/Skills/sup_dex.lua:1617` and `:1650`: Culling Strike I and II carry a CanCull flag that needs the enemy to be
  Rare or Unique, and both need an Attack that Hits. Culling Strike II adds 20% threshold "on cull".

Headless runs (tools/pob_headless.py, same commit), first loadout of each file with its own Config:

| Build | Main skill | Without a Culling Strike support | With one |
|---|---|---|---|
| Storm Bell Invoker | Siphoning Strike (crit 61.72%) | 0, Culling DPS 0 | 5%, multiplier 1.0526, Culling DPS 313,261 |
| Flame Breath Rakiata | Oil Barrage | 0 | 5%, multiplier 1.0526 |
| ladder-ShammaYesMamma | Oil Barrage | 0 | 5%, multiplier 1.0526 |
| Banner bomber | Hammer of the Gods (crit 5%) | 0 | 5%, multiplier 1.0526 |
| Eviscerate Gemling | Eviscerate (crit 39.34%) | 0 | 5%, multiplier 1.0526 |
| Eviscerate Invoker | Eviscerate (crit 39.34%) | 0 | 5%, multiplier 1.0526 |
| Toad Gemling | Elemental Weakness (not an attack) | 0 | 0 |

## Capture notes

- The labels and positions come from the source. The PoB window itself was not opened.
- The harness's client constants (D-game-constants-1_0) and the game glossary (R-0595, "Culling Strike") give the same
  four thresholds.
- Storm Bell's figure was measured by removing its Culling Strike I; the others by swapping Culling Strike II into the
  last support slot.
