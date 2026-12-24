---
id: R-0694
title: 1.0.1 client capture - hidden world objects, placements and off switches (Act 1, 5, 6, endgame maps)
summary: 1.0.1 .ot/.arm/.tmd/.tdt text for secret-shaped objects, their placement, gates and NEVER_SET rows.
source_type: client-files
source_url: https://patch-poe2.poecdn.com/1.0.1.1.2/Bundles2/ (bundle text in /tmp/a2/txt/metadata; tiles .tdt fetched 2026-12-24); dat-export f583c80 (1.0.1.1.2) vs 11785c7 (1.0.0c)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets sweep d2 (subagent)
---

## Capture

Method: every `.ot` outside monsters/effects/skills/items was scanned for secret-shaped keys
(`targetable = false`, `no_highlight`, `required_quest_flag`, `required_item`, `NEVER_SET`, `secret`,
`hidden`, `throw`, `insert`). Placement was taken from `.arm`/`.tmd` text (object paths, including
`rare:`/`magic:` chest slots) and from the UTF-16 strings of all 30,521 `.tdt` tiles. 1.0.0c comparison:
the earlier 1.0.0c text extraction (/tmp/hs/txt) and dat-export 11785c7. Full scan:
`secret-shaped-objects-scan-1-0-1.tsv` (648 objects); NPCTalk NEVER_SET rows: `npctalk-never-set-1-0-1.tsv`.

### What 1.0.1 added that is secret-shaped
- 126 new `.ot` files, of which only these are world objects: `Act5/5_7/Objects/Puzzle_Switch`
  (display "Switch", art `TempleStatuePuzzle/TempleStatuePanel.ao`, state `disabled` makes it untargetable),
  `ThrowInteraction1..4` (invisible throw points, animations AbyssThrowItems / ThrowItems2..4),
  `abysshub/objects/AbyssWell2` ("Throw Coalesced Essence", placed in `abysshub.arm`, area Abyss_Hub (Act 2, level 22)
  "The Well of Souls"), `ChestMapOwnerOnly`, Act 4 interlude landmark chests and three Wayfinder pointers.
- MiscObjects (server-spawned objects) gained 24 rows; the only puzzle-shaped ones are row 962
  `StatuePuzzleSwitch` -> `Puzzle_Switch` and `ThrowInteraction1..4`.
- `Puzzle_Switch` is placed in no `.arm`, `.tmd` or `.tdt`; it is spawned by the server. The panel art
  `templestatuepanel.ao` already existed in 1.0.0c, unused. The Ring of Statues room
  `5_7/rooms/unique/landmark_statuepuzzle_01.arm` is unchanged: 8 `Puzzle_Toggle` statues (types: Toggle x3,
  StartOn x2, StartRandom x3) around `Puzzle_Chest` (OriathSarcophagus_04, preloads gold piles) and
  `Puzzle_Controller`. Minimap icon "Virtuous Statues" (MinimapIcons 1123); reward flag
  `Act5TemplesStatuePuzzleRewardPickedUp` (5780), also `Act5TemplesPuzzleChestOpened` (6335).
- No NPCTalk row gained or lost NEVER_SET (flag 72) in its required-flags column `[rid]_28` between 1.0.0c and
  1.0.1 (226 rows carry it in both).

### Chains read from the client (all unchanged 1.0.0c -> 1.0.1 unless said)
- Sin lift (Eternal Pantheon): `Sin_EntranceSwitch` (altar "Switch", 4 s interaction, AreaTransition) in
  `5_7/rooms/temples/temple_of_agriculture_4open_01..04.arm`; drives `Sin_EntranceLift` (tile
  `temples_interior_basementdoor_cc_01.tmd`) down to `5_7/rooms/unique/basement_01.arm` (Sin shrine title,
  Sin cleric rare, NPC `Four_Act5/SinBook` "The Book of Sin", NPCTalk 2379, no required flag).
  `Four_Act5/TemplesSinShrine` is hidden in code: "Remove this once this is ready for dialogue"
  (HideMinimapIcon, DisableRendering, DisableTargetable, DisableHighlighting).
- Undercroft to Den of Pleasure: `5_12/Objects/DenBookshelf_Door` ("Secret Panel", TriggerableBlockage) in tile
  `oriath/tunnels/feature/tunnel_to_den_transition_01.tmd`; made untargetable when built in G5_4 (one-way).
- Cisterns: `WaterfallButton` ("Switch", BrickSwitch) in `oriath/cistern/features/waterfall_hideaway_01.tmd`
  with `WaterfallSecretEntrance`; Rafe variant `WaterfallButton_RafeLandmark` needs
  `Act5PrisonerSuppliesQuestStarted`. Smugglers' stashes: `5_3_1/rooms/unique/special_01.arm` and
  `special_02.arm` (tag "WaterWallFeature", no minimap) with chest slots
  `rare:/magic:Metadata/Chests/CisternHiddenRoomChest1` (x3); chests become targetable only with
  `Act5CisternNearSmugglersStash1/2`; looted flag `Act5CisternSmugglersStashLooted1/2`.
- Estate of the High Templar: golden bust `SecretDoorSwitch` ("Golden Bust", hide_hover) in
  `5_11/rooms/unique/lever_room_upper_right_01.arm` opens `SecretDoor` (tile `oriath/dominus/feature/
  secretdoor_01.tmd`); `FakeMapDevice` is commented out: "Have disabled map device interaction, is inoperative
  for now". `map_device.arm` changed in 1.0.1 only by a rotated layout (same 4 `MapDeviceLandmarkChest_Magic`).
- Noble Terraces bells: `BellAlchemy` "Bell of Felicity", `BellChance` "Bell of Hope", `BellRegal` "Bell of
  Auspice" in `oriath/domes/feature/bell_feature_01..03.tmd`; each disabled by its `...BellReward1` flag.
  QuestFlags also hold Reward2/Reward3 per bell (5890-5898) and `Act5NobleTerracesBellsComplete` (5899); no
  client object reads Reward2/3 or BellsComplete.
- Act 6 Kaladi: NPC `Four_Act6/WaterPriestess` "Take Gift" (NPCTalk 2365, no required flag, sets
  `G6_2UniqueGiftTaken`); room `6_2/rooms/unique/underwater_feature.arm`.
- Act 1 Shadow crypt: `GraveSecretDoor_2` (proximity 40, `required_quest_flag = "IsShadow"`),
  `GraveyardSideDoor` in `1_7/rooms/unique/grave_secret_2.arm` (transition "teleport3-Stairs") to
  `shadow_crypt_01.arm`; Prospero NPCTalk 2627 (no required flag) and 2628 Offer (requires
  `HasAssassinContracts`); all byte-identical to 1.0.0c; no NEVER_SET.
- Crypt map (MapCrypt): rooms `crypt/rooms/unique/secret_gallery_1..3`, `secret_deadend_1..3`,
  `checkpoint_secret_gallery/deadend` each have a "pillar_switch" (`Crypt/Objects/CryptSecretDoorSwitch`,
  label "Switch", PillarSwitch art) and a "secret_door" (`CryptSecretDoor`, Thick_Hidden_Door tile) and 10-11
  "magic" chest slots behind it. Graph `crypt_01.dgr` places "secret_ledge" and "collapsed_secret" nodes.
- Hushed Sanctuary `MerchantStatue` (Makoto): `Targetable { targetable = false }` + `InteractionAction`, no
  label, server-driven. Only 22 `.ot` share "targetable = false + InteractionAction"; besides Makoto's statue
  and the Breach back-room object the rest are story NPCs, Ritual pinnacle buttons, Conquerors treasury door 2
  and Ritual map-boss altar (Aoife's body, needs `EndgameRitualKingInTheMistsDefeated` and the league flag
  `EndgameQuestForestKingRevealed`).
- Held-item landmarks with visible labels: Act 1 Knight's Sword ("Return the Sword", needs
  `KnightsSwordHeld`), Act 3 Aggorat cauldron (Red/Green/Blue Mushroom), Act 3 Gold Idols 1-6, Act 4 map
  fragments 1-4 and Tattoos 1-3, Act 5 Harbour boatshed key -> `FaustusBoatLandmark` chest.
- Ghetto map: its rooms (`maps/ghetto/rooms/*`) hold only the Midwife boss arena objects, checkpoints and
  league markers; no NPC, key or locked chest is placed in any Ghetto room or Slums tile used by it.

### Off switches found in the scope
- Hunting Grounds "bird" stones `doodads/maps/birdlevel/stonehengeact1..6`: `required_quest_flag =
  "NEVER_SET"`, label "[DNT-UNUSED] Avian Sigel - The Pale One" (ClientStrings 8508).
- `Four_Act3/ServiChildZigguratEncampment` minimap icon `show_flag = "NEVER_SET"`; Ritual effigy
  `RitualWendigoBuildableEffigyNonQuest` `serialisation_start_flag = "NEVER_SET"`; Act 4 `ShipHelm`.
- NPCTalk `[rid]_28` = NEVER_SET: 226 rows, among them 2225 Chayula "Gift the Eye of Chayula", 4-6 Fish
  "_no_rod"/"_have_rod"/"Claim Fish Reward", 2158 AoifeHub "The Queen In The Mists", 1700-1702 Navali card
  trade, 1008-1068 Doryani endgame town lines, Expedition endgame vendors.

## Capture notes

Text bundles are reliable for object logic; what the server spawns (MiscObjects), drops and dialogue
visibility is not in the client. A `.ot` with no placement may still be placed by an `.arm`/`.tgt`/graph this
extraction lacks (only `.arm`, `.tmd`, `.dgr`, `.tdt` were indexed). 1.0.0c baseline text is the earlier
extraction in /tmp/hs (dated 2026-12-22).
