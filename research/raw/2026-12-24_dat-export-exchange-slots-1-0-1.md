---
id: R-0672
title: dat tables 1.0.1.1.2 vs 1.0.0.5.3 - exchanges, secret uniques, Kalandra line
summary: 1.0.1 dat: exchange 6 gets own inventories and loses its output slot; new exchange 7 (Elysium); Echo of Kalandra priced.
source_type: client-files
source_url: dat-export f583c80 (1.0.1.1.2) vs 11785c7 (1.0.0c), current/poe2/heuristics/csv
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets recheck agent a2 (Claude)
---

## Capture

Not included: text from the game's files. What the tables show (row numbers are 1.0.1):

- GraphicalItemExchange: new row 6 `UniqueExchange7` (background = exchange 5's art). Exchange 6's panel
  height went 773 -> 583, and it gained a new reference column value rid_76 = 1449 (target table unknown).
- GraphicalItemExchangeSlot: exchange 6 slots 12-15 moved from inventory 129 to 134; the 1.0.0c exchange 6
  output slot (2x2, `output_inserted`) is gone. New rows 16-17: exchange 7 input 2x3 (ItemCondition 31,
  `item_inserted`) and output 2x3 (exchange 4 glow art).
- Inventories: new 134 UniqueExchange6Input (6x4), 135 UniqueExchange6Output (2x4), 136/137
  UniqueExchange7Input/Output (2x4). In 1.0.0c exchange 6 had no inventory of its own: it borrowed
  129/130 (UniqueExchange5Input/Output; input accepts ItemCondition 25 `UniqueExchangeTemp`).
- ItemConditions: new 31 `UniqueExchange7Input1` = item class 9 (One Hand Sword), Words 643 "Elysium"; new 30 `Equipment`.
  Exchange 5 rows (17 input Sacred Flame, 18 output Edge of Confluence) unchanged.
- UniqueGoldPrices: Echo of Kalandra 0 -> 50741 (same patch as Goldshaper 0->23210, Gatecrasher 0->9680,
  Zalatl's Ire 0->41448, which the notes say were enabled). Graveturn Bell 0 and Silver Wolves Heirloom 0
  (unchanged). Requiem 46020 (unchanged).
- UniqueStashLayout: Echo of Kalandra and Silver Wolves Heirloom changed to "hidden when empty"
  (ShowIfEmpty flags 1 -> blank), joining Sable Edge, Penance, Belmund's Bandolier and others.
- BaseItemTypes `Metadata/Items/Currency/MoltenLump` (Coalesced Essence, now row 5906): bool_225 "" -> 1
  (the only base item that changed that flag; it is set on reliquary keys, invitations, Origin
  Core/Cradle/Spark and similar slot items). The French name was the English placeholder in 1.0.0c and is
  translated in 1.0.1 ("Essence amalgamée").
- New in 1.0.1 (absent from the 11785c7 BaseItemTypes; rows 5855/5856 in f583c80): two Abyss quest items called "Perfect / Depleted
  Coalesced Essence" (`AbyssUnderworldBoatTokenLeftEye/RightEye`).
- NPCTextAudio: one new row, 29884 `Misc_WildLine`, NPC 737 Kalandra (Fractured Lake),
  audio `Maps/Kalandra/Kalandra/Misc_Wildline.ogg`: Kalandra asks the player to swear to be her
  herald and "echo" her coming. One row removed (Valen_Emerge_2).
- QuestFlags: no change. WorldAreas: no new area. MonsterVarieties: new `VaalForgemasterMAPUBER_` (no
  pack or area references it). MiscObjects: new ThrowInteraction1-4, ForgeMasterLavaSTANDALONEUber,
  StatuePuzzleSwitch, WispTrap.

## Capture notes

The dat-export is a heuristic export, so column names like rid_76 and bool_225 are guesses. Table rows
are exact.
