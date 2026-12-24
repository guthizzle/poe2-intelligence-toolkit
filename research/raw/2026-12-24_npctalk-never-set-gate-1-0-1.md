---
id: R-0691
title: 1.0.1 client, NPCTalk rows gated on flag NEVER_SET, including "Gift the Eye of Chayula"
summary: NPCTalk flag NEVER_SET gates switched-off dialogue (old Expedition vendors, Navali cards) and the Eye gift line.
source_type: client-files
source_url: dat-export f583c80 and 11785c7 NPCTalk.csv (column [rid]_28), QuestFlags.csv, NPCs.csv
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

QuestFlags row 72 = `NEVER_SET`. NPCTalk column [rid]_28 is a list of flags an option needs: for example the
Dreamer's lore topics chain on it ("Who Is The Enemy?" needs `ChayulaOnWhoAreYouSeen`).
- 226 rows hold flag 72 there, in 1.0.0c and in 1.0.1. 162 hold only flag 72.
- Among them: the endgame copies of Rog, Tujen, Dannig and Gwennen ("Buy Items", rows 1277, 1288, 1294, 1319) while the
  Act 4 Rog and Dannig "Buy Items" rows (639, 654) have no flag; Navali in Halls of the Dead "Trade Divination Cards"
  (1700) while Cadiro's (39) has none; the Fish dialogue rows 4-6; many `[DNT]` rows; Dannig "Weave a Lore" (1309).
- Row 2225, NPC 954 `Metadata/NPC/League/Breach/Chayula` (the back-room Dreamer, the same NPC whose topics
  Introduction to The Final Move appear in game), "Gift the Eye of Chayula": [rid]_28 = [72], unchanged since 1.0.0c.
- The working exchanges 3 and 4 (Hinekora's Will, Makoto) have no NPCTalk row: they open from world objects.

## Capture notes

Reading [72] as "switched off" rests on the pattern above; the server could in principle ignore it. No exception was
found where a row gated only on flag 72 is known to show in 1.0.
