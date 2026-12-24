---
id: R-0673
title: Client table diff 1.0.0c (dat-export 11785c7) vs 1.0.1 (f583c80, client 1.0.1.1.2), secret-related tables
summary: 1.0.1 tables: exchange 6 fire prompt, new exchange 7 (Elysium), Origin reactor 2, Echo gold price.
source_type: client-files
source_url: dat-export heuristics/csv, commits 11785c7 and f583c80 (current/poe2/heuristics/csv/<Table>.csv)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets sweep, agent a1
---

## Capture

Row numbers are 1.0.1 rownums unless marked old. References are resolved against the same commit's tables.

### GraphicalItemExchange (6 -> 7 rows)
- Row 5 `UniqueExchange6`: i32_32 773 -> 583 (the window got shorter); new column rid_76 = 1449 =
  ClientStrings2 1449 `UniqueExchange6Confirm` "Cast them into the fire?" (new string). Other exchanges have rid_76 "".
- New row 6 `UniqueExchange7`, BackgroundArt `Art/2DArt/UIImages/InGame/UniqueExchange/5/BG` (the
  exchange 5 art), same geometry as exchange 5 (171, 485, 196).

### GraphicalItemExchangeSlot (17 -> 18 rows)
- Old: exchange 6 slots 12-15 used Inventory 129 `UniqueExchange5Input` at x offsets 2/4/6 and 0,3,
  and slot 16 (`output_inserted`, Inventory 130 `UniqueExchange5Output`, 2x2) was its output.
- New: exchange 6 slots 12-15 use Inventory 134 `UniqueExchange6Input` (offsets 0/2/4 and 0,3),
  conditions unchanged [21]..[24]. There is **no exchange 6 output slot** any more.
- New slot 16: exchange 7 input, Inventory 136 `UniqueExchange7Input`, 2x3, condition [31], state `item_inserted`.
- New slot 17: exchange 7 output, Inventory 137 `UniqueExchange7Output`, 2x3, no condition, glow art of exchange 4.

### Inventories (+4)
134 `UniqueExchange6Input`, 135 `UniqueExchange6Output`, 136 `UniqueExchange7Input`, 137 `UniqueExchange7Output`.
(135 exists but no slot uses it.)

### ItemConditions (+2)
- 30 `Equipment` (no class, bool_32 = 1).
- 31 `UniqueExchange7Input1`: ItemClasses [9] = One Hand Swords, Words 643 = "Elysium".
- 21-24 unchanged: Redbeak (34), Bluetongue (1508), Greentusk (1509) as class 9, Mageblood (1396) as class 21.
- 26 `MoltenLump` now BaseItemTypes 5906 (index shift only), 27-29 the three Four two-hand-sword uniques (shift only).

### GraphicalItemReceptacle / Slot
- New receptacle 7 `ArbiterOfDivinityMicrowave2` (same art and strings as `ArbiterOfDivinityMicrowave`).
- Its slots: 16 `lump` accepts BaseItemTypes [5906] = `Metadata/Items/Currency/MoltenLump` "Coalesced
  Essence"; 17 `seed` accepts [4357, 5099] = Origin Spark (pinnacle key and quest copy).
- The original reactor (row 6) keeps `egg` = Origin Cradle and `seed` = Origin Spark.

### BaseItemTypes (new rows relevant here)
- 5855 `Metadata/Items/QuestItems/Gallows/Endgame/AbyssUnderworldBoatTokenLeftEye` "Perfect Coalesced Essence", class 3, 2x2.
- 5856 `.../AbyssUnderworldBoatTokenRightEye` "Depleted Coalesced Essence", class 3, 2x2.
- ItemVisualIdentity: `AbyssUnderworldBoatTokenPerfect` = CoalescedEssence3.dds, `...Depleted` =
  CoalescedEssence4.dds; plain Coalesced Essence keeps CoalescedEssence2.dds.
- New Runeforged bases: FourOneHandSwordVerisium1a/1b "Runeforged Shortsword", FourOneHandSwordVerisium3
  "Runeforged Sanctuary Sword" (class 9, 2x3), FourTwoHandSwordVerisium6b "Runeforged Arced Blade"
  (class 15, 2x4), three Runeforged daggers, Runeforged Piercing Crossbow, 19 Runemastered armour bases.

### Words
No new unique names (only tag re-indexing and translations).

### UniqueGoldPrices (631 -> 632)
- 0 -> nonzero: Echo of Kalandra 50741, Gatecrasher 9680, Goldshaper 23210, Zalatl's Ire 41448.
- New: Anoint in Blood 42621 (a new unique Conquerors tablet).
- Still 0: Graveturn Bell, Silver Wolves Heirloom (and the usual list of legacy/removed names).
- Unchanged: Requiem 46020, Elysium 10899, Sacred Flame 32469, Edge of Confluence 10899, Mageblood 39473,
  Redbeak 9091, Eye of Chayula 23049. Eye of the Dreamer still has no gold row.

### UniqueStashLayout (517 -> 518)
- ShowIfEmptyChallengeLeague / ShowIfEmptyStandard went 1,1 -> blank for **Echo of Kalandra** and
  **Silver Wolves Heirloom** (they no longer show as empty slots). Before 1.0.1 only Forbidden Gaze,
  The Wailing Wall, Merit of Service, Infernoclasp, Wylund's Stake, The Fallen Formation, The Deepest
  Tower and Guiding Palm were hidden like this.
- New row: Caged Mammoth. Requiem, Graveturn Bell, Gatecrasher, Zalatl's Ire unchanged (shown).
  Goldshaper and Eye of the Dreamer have no row in either version.

### CharacterAudioEvents / CharacterTextAudio
- New event 1801 `Misc_21`, no quest flag (Misc_15, 17-20 have flags 7109, 7111-7114), i32_131 = 1.
- Lines 25770-25781: "Yes." for most characters, "Aye." (Huntress, Druid), "Okay." (Mercenary), silent null for two
  slots. They reuse existing `*_Yes_0N.ogg` recordings.
- No other new or changed player lines. Misc_01-20 unchanged.

### NPCTextAudio
- New 29884 `Misc_WildLine`: "Swear to me. Be my herald. Echo my coming across your domain. Do you
  accept?", audio `Audio/Dialogue/4.0/NPC/EndGame/Maps/Kalandra/Kalandra/Misc_Wildline.ogg` (the
  Fractured Lake Kalandra folder). That .ogg is not in the 1.0.1.1.2 bundle index.
- Kalandra_Misc_One/Two_A/Two_B/Three unchanged. Other changes: Valen line rewrite, one row removed (Valen_Emerge_2).

### ClientStrings / ClientStrings2
- New ClientStrings2 1449 `UniqueExchange6Confirm` "Cast them into the fire?"; 1452 `AbyssWell2Label`
  "Throw Coalesced Essence".
- Changed ClientStrings2 1303 `DisplayCaseExtra` "The Still Hollow" -> "Where Echoes Lie Still"
  (display text of the Conquerors `AdditionalChest` reward display case).
- The rest are Conquerors, shrine, controller and typo strings.

### MiscObjects / MiscAnimated (new, relevant)
`ThrowInteraction1`..`4` (generic `AbyssThrowItems` interactions), `ForgeMasterLavaSTANDALONEUber`,
MiscAnimated `ForgeMasterBeamer`. MonsterVarieties: new 1444 `VaalForgemasterMAPUBER_` "Gulzal, the Living Furnace".

### Environments
New 1836 `MapUniqueLake_dark` (Lake_dark.env).

### Expedition2VerisiumCrafts (811 -> 838)
27 new rows, 2 changed (see verisium-crafts-diff-1.0.0c-1.0.1.tsv). Exchange uniques:
- Redbeak: Shortsword -> Runeforged Shortsword (Verisium1a), 340 Verisium + Medved's Crest of the Circle.
- Bluetongue: Shortsword -> Runeforged Shortsword (Verisium1b), 310 Verisium + Medved's Crest of the Circle.
- Greentusk: Sanctuary Sword -> Runeforged Sanctuary Sword, 1720 Verisium + Uhtred's Crest of the Chalice.
- Edge of Confluence: Arced Blade -> Runeforged Arced Blade (Verisium6b), 2500 Verisium + Uhtred's Crest of the Chalice.
- NewUniqueName is blank on all rows: the item keeps its unique name. Mageblood, Sacred Flame, Elysium,
  Eye of Chayula, Hiltless's row (Verisium6, existed in 1.0.0c) are not changed.
- Also new, not in the patch notes' weapon list: 19 Runemastered armour uniques (The Leviathan, The
  Wanderer, The Fallen Formation, Daresso's Defiance, Sorrowshroud, Abyssus, The Honoured Dead, The
  Hallowed Monarch, Fidelio, The Celestial Brace, Dreamer's Benediction, Torchoak Step, Kaom's Roots,
  Seven-League Step, Duskblight, Nightwalker, Aegis Aurora, Stalwart Ode, Caged Mammoth).
- ClientStrings `VerisiumSmithingUIInfoAct3`: "Unique Weapons and Armours can also be Runeforged,
  upgrading their Base Type. Runeforging a Unique Item costs a Kalguuran Crest as well as Verisium."
  The station is `CraftingBenchExpedition` "Verisium Anvil".

### Unchanged tables (checked)
QuestFlags (no added, removed or renamed flag), NPCTalk, NPCVendorDialogue, NPCConversations,
QuestItems, WorldAreas (two hideout renames only), Achievements (one typo), quest-gated PassiveSkills
(same 40 rows, same flags; only normal node renames), unique and Verisium Mods (only UniquePackleader1
changed; no new mod rows for Requiem, Echo of Kalandra, Graveturn Bell, Silver Wolves Heirloom,
Coalesced Essence or Eye of the Dreamer; new unique-tablet, Hand Wraps and Verisium implicit mods).

## Capture notes

Columns are heuristic names from the dat-export. "rid_76" on GraphicalItemExchange is inferred to point
at ClientStrings2 because its value matches the new `UniqueExchange6Confirm` row exactly. Slot
coordinates and sizes are column guesses consistent with earlier captures (R-0030). Helper scripts were
kept outside the repo; full tables: mods-unique-verisium-changed-1.0.1.tsv, verisium-crafts-1.0.1.tsv,
verisium-crafts-diff-1.0.0c-1.0.1.tsv.
