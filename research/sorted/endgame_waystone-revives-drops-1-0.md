---
id: S-0236
title: Waystone revives per modifier and waystone drop chances, 1.0
summary: 5 revives at 0-1 mods, one fewer per extra mod, none at 6+; drop chance only qualitative, +10-25% per mod.
domain: endgame
from: [R-0271, R-0274, R-0090]
game_version: 1.0.0
status: curated
---

## Claims

- Client: modifiers on a waystone reduce "Revives Available"; no count in client data. Revives
  are stored as map portals (Stitch the Flesh adds `map_contains_+_portals` = 1). (client) [R-0271]
- 0 mods = 5 revives (6 attempts), 2 = 4, 4 = 2, 6+ = 0 (raiddex 1.0; exiledbench 0.5.5 gives the
  same 0/2/4 values); 5 mods keep one revive, a 6th removes all (dving 1.0). [R-0274]
- Stitch the Flesh revives "may not exceed 6" (official 1.0 notes). [R-0090]
- Waystone drops: final Powerful Map Boss only can drop a higher tier; final Rare can drop the
  same tier; chance falls with tier and rises with mods (client text, no numbers). [R-0271]
- Each waystone mod adds its own share of "Waystone Drop Chance" (+10, +15, +20 or +25% by mod;
  exiledbench 0.5.5). [R-0274]

## Conflicts

- 0 mods = 5 revives [R-0274 raiddex, exiledbench] vs 6 revives (guides-factory) [R-0274].

## Gaps

- Base drop percentages: not in client data or any found source (in-game test on the page).
