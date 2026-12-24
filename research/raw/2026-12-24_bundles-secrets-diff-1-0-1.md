---
id: R-0671
title: 1.0.1.1.2 bundle files for the Kalandra chain, the Origin reactor and the Molten Vault, against 1.0.0c
summary: 1.0.1 files: Essence throw point at Well of Souls, Origin reactor 2, darker lake throw, uber Gulzal.
source_type: client-files
source_url: https://patch-poe2.poecdn.com/1.0.1.1.2/Bundles2/ (compared with 1.0.0.5.3 bundles and the earlier extraction)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets sweep, agent a1
---

## Capture

Path index: 5,045,454 paths (1.0.1.1.2) vs 5,027,169 (1.0.0.5.3); 23,468 added, 5,184 removed.

### Origin Tower (Arbiter of Divinity)
- New `metadata/terrain/gallows/endgame/divinity/objects/arbitermicrowave2.ot`: invisible
  (`disable_rendering`), states `visible; seed; lump; keys_socketed`, targetable only for
  `IsMapOwner`, `on_state_visible_1 = EnableTargetable()`. No league flag (reactor 1 needs
  `ArbiterOfDivinityMicrowaveUsable`).
- `divinity/rooms/combinator_01.arm` gains one placement (only change): `ArbiterMicrowave2` at 224,223,
  next to `ArbiterMicrowave` (206,230, the Precursor combiner device) in the Origin Engine room.

### The Well of Souls (Act 2 Abyss_Hub, topology Abyss_Hub.dgr)
- New `metadata/terrain/gallows/leagues/abyss/abysshub/objects/abysswell2.ot`: display text
  `AbyssWell2Label` ("Throw Coalesced Essence"), animation `AbyssThrowItems`, states hidden (0) /
  shown (1) / used (2); on use it attaches `Metadata/Terrain/Maps/UniqueLake/Objects/GemModel01Drop.ao`
  (a new file in the Fractured Lake folder) to the right hand.
- `abysshub/rooms/abysshub.arm` gains `AbyssWell2` at 286,316 (pale-green cylinder), beside the
  existing `AbyssWellInteractable` (306,307). The endgame hub (`endgameabysshub`) and the pinnacle arena
  do not have it.

### The Fractured Lake (MapUniqueLake)
- `objects/causewayend.ot` changed: still `serialisation_start_flag = "ConqueorsVarekPostCrafting"`;
  animation `AbyssThrowItems` -> `ThrowItems2`, weapons hidden; on use attaches the GemModel01Drop,
  plays music `Audio/Music/Endgame/Endgame_UniqueMaps/LakeOfKalandra/Sword_Start`, and on stop applies
  `MapUniqueLake_dark` (new `lake_dark.env`) to the player for 4 s.
- `rooms/mirror.arm`: adds a `MirrorMusicSector` with `BossMusicFade.env`. `causewaytrigger.ot` unchanged
  ("Come... do not be afraid." on SeenMirror). `kalandratile_02.tdt` changed (binary, not decoded).

### Echo of Kalandra (internal Iter Exsilium)
- New `metadata/characters/timelines/uniques/echoofkalandra/mirrored_blade.atl` (kneel / prayer
  two-hand-sword animation, sounds `.../2HSwords/EchoOfKalandra/Foley_Start, Cast, Foley_Kneel, Glass, Sword_Charge_OnAct`).
- Iter Exsilium effect files 119 -> 180. New: `glass_lake_throw`, `glass_forge_throw` (.pet/.epk),
  `glass_mirror_break.pet`, `glass_sword_pulse/surge`, `glass_cutout`, forge-drop lava materials,
  red/green/blue glass sword materials. Already in 1.0.0c: `galss_forge_drop.ao` (three sockets named
  fx_red, fx_blue, fx_green), `galss_forge_imact.ao`, `galss_lake_drop.ao`.
- poe2db (R-0677) names the item's granted skill "Reflection".

### Molten Vault (MapVaalFoundry) and Gulzal
- `rooms/unique/boss.arm` and `boss_small.arm`: five `UberForgeMasterMarkers` added (one camera pull-back
  removed). `ForgeController` is still placed once in boss.arm. `workshop/st_03.arm` loses a FrostCoreSpawner.
- New `vaalforgemastermapuber.ot/.act`, `objects/uberforgemastermarkers.ot`, `lava/lavasundersuber.ot`,
  `lava/sunaurastandaloneuber.ot`; MonsterVarieties `VaalForgemasterMAPUBER_` (same name, Gulzal).
- `vaalforgemastermap.act`: `Idle = "idle_01"` -> `"idle_no_audio"` (only change).
- `miscellaneousobjects/bossfightobjects/forgecontroller.ot` changed: `boss_encounter` moved from a
  plain shared state to `define_shared_checkpoint_state`; old `on_state_boss_encounter_2 =
  EnableTargetable()` is now `on_or_create_state_boss_encounter_2 = DisableTargetable()`. Targetable only
  through `lava_flow_4` when not aborted and boss_encounter is 0 or 2. Still gated by `LavaFlowStarted`.

### Unchanged (byte-identical to 1.0.0c)
Monastery of the Keepers hub (`backroomobject.ot`, `hub.arm`), Chayula NPC files, Hinekora objects,
Sinkhole rooms, Sacred Flame (Arbiter of Ash) area, every other endgame pinnacle area file, Trial of the
Sekhemas objects and boss rooms. No new Zarokh, Sekhemas or Elysium files.

### Art
- Exchange 6 background (`uniqueexchange/6/bg.dds`, 624x688) still draws a bottom output box; the
  table now crops the window to 583 high.
- Coalesced Essence icons: 2 = plain rock with faint colour, 3 (Perfect) = same rock glowing red,
  green and blue, 4 (Depleted) = grey.

## Capture notes

Files decoded as UTF-16 text. "Not in the index" for Misc_Wildline.ogg means no such path in 1.0.1.1.2;
the line may still ship later. Server-side exchange openers do not appear in client files (R-0031).
