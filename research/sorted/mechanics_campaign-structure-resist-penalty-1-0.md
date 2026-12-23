---
id: S-0227
title: 1.0 campaign structure and the resistance penalty
summary: Six acts, area levels 1-15/16-31/33-45/46-53/54-60/61-64, maps 65+; -10% per new act, -60% endgame.
domain: mechanics
from: [R-0250, R-0251, R-0253, R-0255, R-0074]
game_version: 1.0.0
status: curated
---

## Claims

- 1.0 has six acts plus Endgame and no interludes in the client Acts table. (1.0.0) [R-0250]
- Area levels by act: Act 1 1-15, Act 2 16-31, Act 3 33-45, Act 4 46-53, Act 5 54-60, Act 6 61-64; endgame transition 65. (1.0.0) [R-0250]
- Client string: "You have reached a new Act and permanently received -10% to all Resistances." (1.0.0) [R-0251]
- PoB penalty labels: Act 1 0%, Act 2 -10% ... Act 6 -50%, Endgame -60%, Fire/Cold/Lightning only. (1.0.0) [R-0253]
- Glossary: "Your Elemental Resistances are lowered as you progress through the game." (1.0.0) [R-0251]
- Community 1.0: -10% each new act, -60% in maps; chaos has no penalty. (1.0.0) [R-0255]
- A client string with level bands (54-59 40%, 60-64 50%, 65+ 60%) is named for the Interludes, which 1.0 removed. (EA leftover) [R-0251]

## Conflicts

- Chaos: client string says "all Resistances" [R-0251] vs glossary "Elemental Resistances" [R-0251], PoB (elemental only) [R-0253] and community "chaos has no penalty" [R-0255].
- A quest row `PoEM_ACT3_CutsceneComplete` gives -30% elemental and -30% chaos [R-0251]; taken as PoE Mobile data, not PoE2.
- Timing: client string ties it to reaching a new act [R-0251]; one guide words it as area-level based [R-0255].
- Start levels: a poe2db table puts the -30% and -50% steps at area levels 45 and 60 [R-0074]; the client's
  acts 4 and 6 start at 46 and 61 [R-0250]. Same penalty in every act; only the boundary level differs.

## Gaps

- None beyond the chaos in-game check.
