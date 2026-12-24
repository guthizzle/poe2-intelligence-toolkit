---
id: R-0688
title: 1.0.1 client, Eye of Chayula exchange trigger (Dreamer dialogue option) and back-room object position
summary: NPCTalk 2225 "Gift the Eye of Chayula" on the back-room Chayula enables BackroomObject; object sits by right brazier.
source_type: client-files
source_url: dat-export f583c80 NPCTalk.csv row 2225, QuestFlags.csv; patch-poe2.poecdn.com/1.0.1.1.2 hub.arm, backroomobject.ot
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

NPCTalk row 2225: NPCKey 954 `Metadata/NPC/League/Breach/Chayula`, DialogueOption "Gift the Eye of Chayula", Category 7,
Script `triggerer.FinishNPCChat(); ForEachOfType( 'Metadata/Terrain/Leagues/Breach/Hub/Objects/BackroomObject',
(){ SetStateTo(chayula_spoken_to, 1); });`, [rid]_28 [72] (QuestFlags 72 = `NEVER_SET`, also used by 226 other
rows including ordinary ones), [i32]_174 [239], [i32]_190 [878], bool_275 1. Same row in 1.0.0c (11785c7).
The other numbers could not be resolved to any client table.

QuestFlags 6376 `EyeOfChayulaHeldSession`, 6377 `UniqueExchange2Used` (Misc_06 player line).

hub.arm: Breach/Chayula at 479,616; BackroomObject (invisible marker) at 489,604; BackroomBrazier at 496,604.
backroomobject.ot: server-only, `targetable = false`, EnableTargetable on state chayula_spoken_to = 1,
interaction_distance_override 60. chayula.ot `ChayulaStartCalloutEye` (lines Misc_One A-C) is called from the server.

In game (2026-12-24, 1.0.1): a player past Xesht heard "Return it to me..." in the back room; no clickable object and
no new dialogue appeared.

## Capture notes

What shows option 2225 is decided on the server. On screen (hub iso view), +x points up-right and +y up-left, so the
object is level with the Dreamer to his right, about two-thirds of the way to the right-hand brazier.
