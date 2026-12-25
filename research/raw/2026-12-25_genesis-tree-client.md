---
id: R-0707
title: Genesis Tree nodes and Hiveblood cost, client tables
summary: Genesis Tree node effects, points and Hiveblood cost per wombgift level from the 1.0.1 client tables.
source_type: client-files
source_url: https://github.com/repoe-fork/dat-export
retrieved: 2026-12-25
game_version: 1.0.1
captured_by: wombgift profit research, 2026-12-25
---

## Capture

- Tables read: PassiveSkills, Stats, BrequelItemResourceValues, BrequelFruitTypes, BrequelTreePassiveUnlocks (client 1.0.1.1.2), and the tree layout file for the links between nodes.
- Points: Currency 15, Amulet 15, Ring 10, Belt 10. 8 per womb come from the Keepers quest line, 2 per womb from Diverse Control, 5 more from Growing Wealth (Currency) and Exquisite Design (Amulet).
- Hiveblood cost = resource value of the gift's level x a percentage of the type: Lavish 75%, Banded 80%, Signet 90%, Ornate 120%, Revelatory 300%.
- Resource value, Lavish: level 65 and 70 210, 75 437, 79 to 85 745. All other types: 65 135, 70 361, 75 745, 79 1058, 80 1137, 81 1217, 82 and up 1297.
- Currency nodes: "Additional Item Chance" +20% each, the last two on the Wild Growth branch +40% each; duplicate and different catalyst nodes +30% each (5 same type, 2 different); Complete Refinement births only catalysts; jewel catalyst chance 4% and 10%; Reappropriated Offspring 0.3% Breachlord Sac; Curse of the Abyss 2% Altered Collarbone; Crystallised Form 2% Essence of the Breach; Rebirth 10% no Hiveblood.
- Belt: Shepherd's Touch 5% crafted modifier, one of "of Coherence", "of Ravaging", "of Binding". Ring: Otherworldly Clutch 10% Breach Ring, Refined Grip 5% of those Refined. Amulet: Forms Beyond Understanding 10% Lament, Portent or Absent; +100% nodes for each; Bloodless 10% no Hiveblood.

## Capture notes

- Birth weights (which catalyst, which orb, which spirit skill) are not in the client.
- The cost formula gives 157 for a level 65 Lavish and 973 for a level 81 Banded, as seen in player videos.
