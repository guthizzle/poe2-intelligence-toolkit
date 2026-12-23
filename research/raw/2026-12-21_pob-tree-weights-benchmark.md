---
id: R-0323
title: Learned passive weights - PoB measurements and shortlist benchmark
summary: 22 builds measured node by node in PoB 0.27; ranker accuracy by ledger size; shortlist vs full scan.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/Calcs.lua (GetMiscCalculator, addNodes/removeNodes)
retrieved: 2026-12-21
game_version: 1.0.0c
captured_by: thread "Weight passive clusters for faster tree building"
---

## Capture

Tool runs on 2026-12-21 with `tools/pob_headless.py` (PoB 0.27.0 at
fe64d19f4060, LuaJIT 2460b3ff) and `tools/tree_weights.py`.

### Speed of one PoB node change

- Cold load of a build XML: about 4 s per process start, then about 0.3 s
  per reload (memory note from the 2026-12-14 optimiser).
- Node change through PoB's tooltip calculator (`GetMiscCalculator`,
  override `addNodes`/`removeNodes`): 0.0113 s per evaluation on the Frenzy
  Spiral Deadeye (8 leave-one-out evals); 798 evals took 10 s of PoB time on
  the same build (about 13 ms each).

### Measured builds (ledger seed, `measure --reach 8`)

15 ladder characters from R-0046 (data/ladder/2026-12-20/tree/pob/) and 7
project builds (Frenzy Spiral Deadeye dev, Lich mana stacker dev, One-shot
Flameblast Infernalist, One-shot Plasma Blast Invoker, banner bomber Knight
upgrades, Effigy poison Assassin variants and leveling). The 0.39s Effigy
file was skipped as a copy of the variants tree. 279 to 1,076 PoB evals per
build; 4,081 ledger rows (PD-000001 to PD-004081), 2.3 MB.

### Ranker accuracy on held-out builds

`check-rank` style test, reach 10, objective DPS% + 0.3 x eHP% per point.
Truth = PoB measurement of every candidate path (245 to 628 candidates per
build, about 440 on average). Rows from the build itself excluded. Share of
the true best 5 candidates that the ranker's top K contains, averaged over
22 builds; ledger subsets drawn at random from the other builds (3 draws
each):

| Other builds in ledger | top 15 | top 30 |
|---|---|---|
| 0 (prior only: stat tags + ladder share) | 30% | 41% |
| 3 | 40% | 57% |
| 7 | 47% | 59% |
| 14 | 52% | 66% |
| 21 | 57% | 69% |

A random top 15 of about 440 would hold about 3% of the best 5.
Spearman rank correlation between ranker and truth, 21 other builds:
0.63 to 0.91 per build.

Tuning tried on the 21-build set (top 15 / top 30): base 56%/72% (before
per-kind prior scale), similarity squared 55%/66%, cubed 44%/64%, prior
weight 0.1 55%/67%, prior weight 2 52%/68%, no prior 52%/63%. Kept: base
with a per-kind prior scale (57%/69%).

### Optimiser: shortlist vs full scan (`optimise --holdout --steps 15 --no-log`)

Evals / seconds / objective gain (% DPS + 0.3 x % eHP):

| Build | Full scan | Shortlist 30 | Shortlist 30 + polish |
|---|---|---|---|
| Frenzy Spiral - dev | 3177 / 48 / +29.7 | 390 / 12 / +29.7 | 843 / 17 / +29.7 |
| Stormweaver Living Bomb (ladder) | 4227 / 77 / +129.7 | 470 / 15 / +125.2 | 942 / 24 / +125.2 |
| Titan HotG (ladder) | 2851 / 38 / +63.1 | 383 / 10 / +63.1 | 804 / 16 / +63.1 |
| Infiltrator Gas Arrow (ladder) | 3383 / 28 / +31.9 | 272 / 10 / +31.9 | 1004 / 13 / +31.9 |
| Lich mana stacker - dev | 3051 / 134 / +41.8 | 243 / 22 / +29.4 | 1159 / 54 / +32.9 |
| One-shot Plasma Blast Invoker | 1976 / 12 / +10.0 | 162 / 5 / +6.6 | 596 / 7 / +6.6 |
| Blood Mage Dark Consequences (ladder) | 1553 / 33 / +14.6 | 145 / 7 / +14.6 | 662 / 15 / +14.6 |
| banner bomber - upgrades | 3631 / 28 / +151.7 | 237 / 6 / +89.1 | 838 / 9 / +89.1 |
| Total | 23,849 / 397 / +472.5 | 2,302 / 87 / +389.6 | 6,848 / 155 / +392.9 |

Several builds show large PoB-only gains (banner bomber +155% DPS,
Stormweaver +130%) alongside eHP losses (Titan -19.6%, banner bomber
-11.2%). These are PoB's numbers for swaps found by the hill climb; they
were not checked against job maps, mapping or the juice boss.

## Capture notes

- All numbers are PoB's, at the pinned commit, with each file's saved
  config. PoB misses re-hits, clear, cooldown value and juice
  (research/curated/build-craft/judging-supports.md, endgame/juiced-map-boss).
- Ladder PoB codes come from poe.ninja exports; their configs were not
  reviewed, so their absolute gains say little about those builds.
- The 0.3 s per XML reload is the 2026-12-14 optimiser's figure, not
  re-timed here.
