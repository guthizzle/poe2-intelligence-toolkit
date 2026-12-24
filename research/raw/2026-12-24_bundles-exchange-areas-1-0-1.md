---
id: R-0670
title: Game bundles 1.0.1.1.2 vs 1.0.0.5.3 - exchange-area objects (Molten Vault, Monastery, Fractured Lake, Origin Tower, Abyss hub)
summary: 1.0.1 client: ForgeController retimed, Gulzal lift fixed, lake throw finished, new ArbiterMicrowave2 and AbyssWell2.
source_type: client-files
source_url: https://patch-poe2.poecdn.com/1.0.1.1.2/Bundles2/_.index.bin
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets recheck agent a2 (Claude)
---

## Capture

Not included: text from the game's files (Grinding Gear Games). Method: pathofexile-dat 16.1.1, all
39,034 `metadata/**/*.ot|.arm|.tmd` from 1.0.1.1.2 extracted and diffed against the full 1.0.0.5.3
extraction from R-0520 (43,085 files). 215 files differ (list: changed-files-1.0.0.5.3-to-1.0.1.1.2.txt),
plus 402 new metadata files (added-ot-arm-tmd-1.0.1.1.2.txt). What we found, described in our own words:

1. `Metadata/MiscellaneousObjects/BossFightObjects/ForgeController` (Molten Vault map, invisible
   marker, no display text; placed at boss.arm 1575,224, 29 units in front of the `mapboss` spawn
   1575,195 on the lift, and at boss_small.arm 103,258 vs boss 103,287):
   - `boss_encounter` moved from a plain shared state to a checkpoint state (kept through death and respawn at the boss checkpoint).
   - 1.0.0c: going to boss_encounter 2 enabled targeting. 1.0.1: going to boss_encounter 1 or 2, or
     being created in it, disables targeting (handlers changed from on_ to on_or_create_).
   - Unchanged: the object only reaches the client after the flag `LavaFlowStarted`; lava_flow 0-3
     untargetable; on lava_flow 4 it is targetable only if aborted = 0 and boss_encounter is 0 or 2;
     aborted 1 disables. Interaction range 30; new console range 40.
2. Molten Vault boss.arm: the boss `lift` sector was listed twice in 1.0.0c; 1.0.1 has one,
   shrunk from 1554-1597 x 174-217 to 1560-1591 x 180-210 (boss_small: 82-125 x 266-309 to 88-119 x
   272-303). The boss elevator object (`VaalFoundryBossElevator`) drives the lift through that sector.
   Four `UberForgeMasterMarkers` were added to each boss room (one replaced a camera-zoom marker).
   New monster `VaalForgemasterMAPUBER_` (+ uber lava sunder, uber sun aura): an uber Gulzal,
   linked from no table but its height row, so it is spawned by the server.
   Gulzal's own map .ot and the lava visuals are unchanged.
3. Monastery of the Keepers: hub.arm, breachhub.tmd, backroomobject.ot, HubBackDoorBlocker,
   HubBackDoor, Chayula, Chayula Proclamation, ChayulaFarmerNearDreamer, back-room braziers and acolytes:
   byte-identical to 1.0.0.5.3.
4. The Fractured Lake `CausewayEnd` (gate flag `ConqueorsVarekPostCrafting` unchanged): the
   placeholder Abyss throw animation became `ThrowItems2` (weapons hidden), a console range was added,
   and on use it now shows a thrown gem model in the right hand, starts the music interlude
   `LakeOfKalandra/Sword_Start` and darkens the map (`MapUniqueLake_dark`). mirror.arm gained a
   music-fade sector. New timeline `characters/timelines/uniques/echoofkalandra/mirrored_blade.atl`.
5. New `Metadata/Terrain/Gallows/EndGame/Divinity/Objects/ArbiterMicrowave2`, placed in the
   Origin Tower Origin Engine room (combinator_01.arm 224,223, 18 units from the Precursor
   combinator `ArbiterMicrowave` at 206,230): server-only, never drawn, no label, no highlight,
   only the map owner can target it, range 100, targetable once `visible` = 1. Its states are visible,
   seed, lump and keys_socketed. The original combinator uses egg, seed, keys_socketed and hide.
6. New `AbyssHub/Objects/AbyssWell2`, placed in abysshub.arm (286,316) beside the Well of Souls
   (306,307): server-only throw-item interaction, hidden until `interactable` = 1, gone after use. Its
   label key `AbyssWell2Label` is in no ClientStrings row. Uses the same thrown-gem prop as CausewayEnd.
7. New generic `MiscellaneousObjects/ThrowInteraction1-4` (one per throw animation), placed nowhere.
8. Exchange-5 scope, unchanged in 1.0.1: everything under `hideouts/monolith`, `maps/arenas/sacredflame`
   and `maps/orbalascrossing`, the Trial of the Sekhemas bosses (apparitionboss), demonclawboss, Confluence. No
   .ot in 1.0.1 except backroomobject defines item_inserted/item_N_inserted/output_inserted (same
   as 1.0.0c).
9. New `Act5/5_7/Objects/Puzzle_Switch` (Eternal Pantheon statue-panel switch, server-placed) and 9
   new bare position tags in 5_7 temple_of_wealth_boss_01.arm. Lead only.

## Capture notes

A full diff of .ot/.arm/.tmd only; .ao, .epk and audio banks were not diffed. Server logic
(what sets lava_flow, boss_encounter, visible, lump) is not in the client. Positions are in tile units.
