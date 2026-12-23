---
id: S-0246
title: Learned passive weights for tree building
summary: How fast PoB node changes are, how well ledger-learned weights rank tree candidates, and what the shortlist saves.
domain: build-craft
from: [R-0323, R-0046, R-0642]
game_version: 1.0.0c
status: curated
---

## Claims

- A passive node change evaluated through PoB's tooltip calculator
  (GetMiscCalculator with addNodes/removeNodes) takes about 11-13 ms on a
  loaded build, against about 0.3 s for reloading the build XML. (1.0.0c) [R-0323]
- Ranking candidate notables by weights learned from other builds' PoB
  measurements puts 57% of a held-out build's true best 5 candidates in a
  top-15 list and 69% in a top-30 list (22 builds, about 440 candidates
  each; random would be about 3%). (1.0.0c) [R-0323]
- The ranking improves as the ledger grows: top-15 share 30% with no
  learned rows (prior only), 40% with 3 other builds, 47% with 7, 52% with
  14, 57% with 21. (1.0.0c) [R-0323]
- A shortlist-30 hill climb used 10.4x fewer PoB evals and 4.6x less time
  than a full scan over 8 builds, reached the same tree gain on 4 of them
  and 82% of the full scan's total gain (389.6 vs 472.5 objective points).
  (1.0.0c) [R-0323]
- Adding one full scan whenever the shortlist stalls ("polish") cost 3x the
  evals of the shortlist alone for +0.8% total gain in that benchmark.
  (1.0.0c) [R-0323]
- The ladder heatmap share of a node (R-0046) is a weak signal on its own:
  the prior (stat-text tags plus ladder share) ranks 30% of the best 5 into a
  top 15; dropping the prior once rows exist lowers top-30 recall from 72%
  to 63%. (1.0.0c) [R-0323, R-0046]
- PoB-only hill climbs trade defence for damage (Titan -19.6% eHP, banner
  bomber -11.2%) and report large gains on builds whose value PoB can't see
  (banner bomber +155% DPS). (1.0.0c) [R-0323]
- Measuring each passive alone, comparing thousands of whole trees by adding
  those effects up and letting PoB judge the best few finds trees a
  step-by-step search misses: Toad Stormweaver level 100 from an empty tree
  29.30M in 5.4 minutes, 23.8M without it, 28.11M for the finished tree.
  Cyclone Gemling from its own tree 4.90M to 5.55M in 3.5 minutes.
  (1.0.0c, PoB) [R-0642]
- PoB leaves out that the cost of some held skills (Cyclone, Flameblast)
  rises with attack or cast speed. (1.0.0c) [R-0642]

## Conflicts

- None.

## Gaps

- Support gems and gear mods are not measured yet (same ledger, change_kind
  support | gear-mod).
