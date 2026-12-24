---
id: R-0687
title: 1.0.1 client, Monastery of the Keepers after Xesht: Ailith cliff jump, Mysterious Acolyte, Chayula swap
summary: Post-Xesht Monastery: Ailith jumps at the training area, reappears at her hub spot; acolyte talks only with Sac.
source_type: client-files
source_url: patch-poe2.poecdn.com/1.0.1.1.2 bundles; dat-export f583c80 QuestStates.csv, QuestFlags.csv, NPCs.csv, NPCTextAudio.csv
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

QuestStates, quest 102 `EndgameLeagueBreach` "Keepers of the Flame" (state 0 = complete; higher numbers come earlier):
- 21 "Defeat It That Was Esh and It That Was Tul." 15 "Pick up the Breachlord Sac." 14/20 "Speak to Ailith ... in the
  Monastery". 13/19 "Search for Ailith at the Genesis Tree." 12/18 "Explore the hidden path beyond the Genesis Tree."
  11 "Speak to the Mysterious Acolyte." (flags BreachPinnacleKeyHeld + EndgameBreachMysteriousAcolyteSeen).
  10 "Give the Breachlord Sac to The Dreamer." 9/8 "Speak to The Dreamer." 7 "Enter the Twisted Domain."
  6 "Fight through the Hiveborn with Ailith." 5 "Defeat Xesht, We That Are One."
- 4 "Return to the Monastery of the Keepers." 3 "Speak to The Dreamer." 2 "Speak to Ailith, First of the Keepers."
  1 "Find Ailith." 0 "Quest Complete - You have defeated Xesht. Ailith has informed you that the Dreamer may not be as
  he appears."

NPCs row 970: `Metadata/NPC/League/Chayula/MonkClone` = "Mysterious Acolyte". NPCTextAudio 21713
`BreachMonkCloneDreamersReturn`: "You bring the flesh of the Lords. Their essence will aid the Dreamer's return. Present it to him."

`monkclone.ot`: Targetable requires league flag `EndgameBreachEshAndTulKilled` AND quest flag `BreachPinnacleKeyHeld`;
on `QuestBreachPinnacleKeyUsed` it plays sac_emerge and DisableTargetable(); `ChayulaAlternateSkin` hides it.
hub.arm places it at 464,632 (back room).

`chayulafarmertrainingarea.ot` (Ailith, hub.arm 40,377, faces `AilithTrainingTarget` at 20,377): appears on
`ChayulaProclamationSeen`, minimap on `EndgameBreachAilithMeetAtTrainingGroundSeen`; on `AilithTrainingGroundsHeard`
plays `pit_fall_01`, hides. Flag 1315 `AilithJumpsOffCliffReaction` exists.
`chayulafarmerpostcliffjump.ot` (Ailith, hub.arm 370,249, same spot as `ChayulaFarmerHub`, beside the six
`HubBackDoorBlocker` at 384-404,279): appears and shows on the minimap on `AilithTrainingGroundsHeard`.

`chayulaproclamation.ot` (458,604): appears on `BreachBossKilledQuest`, removed on `ChayulaProclamationDisappear`.
`chayula.ot` (Breach/Chayula, 479,616): rendered and targetable only from `ChayulaProclamationDisappear`; function
`ChayulaStartCalloutEye` plays Chayula_Misc_One_A-C ("What is that you have?" ... "Return it to me..."); state
`backroom_object_anim` plays Chayula_Misc_Two/Three. `backroomobject.ot`: server-only, `targetable = false`, enabled on
state `chayula_spoken_to`; states item_inserted, item_consumed.

## Capture notes

Which server event sets `ChayulaProclamationDisappear` is not in the client; quest completion after "Find Ailith" is
the best candidate (inference). Bundles 1.0.1.1.2 as extracted for R-0670; these files are unchanged from 1.0.0c there.
