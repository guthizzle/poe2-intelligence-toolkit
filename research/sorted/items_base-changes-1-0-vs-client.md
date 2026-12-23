---
id: S-0230
title: 1.0.0 per-base speed, crit, reload and level lines vs client data
summary: 1.0.0 base speed/crit/reload/level lines vs client: 136/149 match; Gemini, Runeforged Bombard, Enlightened Robe differ.
domain: items
from: [R-0090, R-0261, R-0263]
game_version: 1.0.0
status: curated
---

## Claims

- The 1.0.0 notes' base lines (R-0090 .txt L1600-1744: attacks per second, base crit, reload,
  level requirement) give 149 base/stat checks against D-item-bases (client 1.0.0.4): 136 match
  exactly. D-item-bases has no reload field; reload was checked against the 2026-12-18 client
  WeaponTypes instead. (1.0.0) [R-0090, R-0261]
- Reload times match the client for Bleak, Dyad, Desolate, Engraved, Painted, Twin, Varnished,
  Runeforged Dyad and Runemastered Dyad Crossbow. (1.0.0) [R-0090, R-0261]
- "Wyrm Quarterstaff" (level requirement 61 line) no longer exists by that name: the same client
  base (FourQuarterstaff13, pre-1.0 "Wyrm Quarterstaff", level 65) is "Aeonic Quarterstaff", level 61,
  in 1.0. So the line is correct under the new name. (1.0.0) [R-0263, R-0261]

## Conflicts

- Gemini Crossbow reload: notes "1.1 second Reload Time (previously 0.8)" [R-0090] vs client 0.8 s
  and PoB pre-1.0 1.1 s [R-0261, R-0263]. The note has old and new swapped. APS 1.55 matches.
- Runeforged Bombard Crossbow: notes "1.6 Attacks per second (previously 1.65), and 0.65 second
  Reload Time (previously 0.6)" [R-0090] vs client 1.55 APS, 0.75 s reload; PoB pre-1.0 was 1.65 /
  0.75 [R-0261, R-0263]. Client matches plain Bombard Crossbow's 1.55 / 0.75.
- Enlightened Robe level requirement: notes "67 (previously 68)" [R-0090] vs client and
  D-item-bases 73 (Runeforged Enlightened Robe also 73); PoB pre-1.0 68 [R-0261, R-0263]. Conqueror
  Plate and Corvus Mantle on the same line match (67).

## Gaps

- None from client data. The in-game tooltip of the three bases would show which value the server uses
  (the client data is what the tooltip reads).
