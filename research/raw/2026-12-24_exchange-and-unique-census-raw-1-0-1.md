---
id: R-0696
title: 1.0.1 client - exchange 5/7 surroundings, Azmadi/Elysium link, Requiem, odd uniques, Bloodvial text
summary: Arbiter arena objects, Doryani computer flags, Azmadi = Zarokh's gift bearer (Elysium), Requiem modless, census.
source_type: client-files
source_url: dat-export f583c80 (1.0.1.1.2) heuristics/csv; bundle text /tmp/a2/txt/metadata (1.0.1.1.2); poe2db.tw/us/{Elysium,Requiem,Kingsguard,Unique_item}; PoB vendor/pob-poe2 Uniques + FlavourText
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets sweep d3 (Claude)
---

## Capture

### Exchange tables (1.0.1)
- GraphicalItemExchange row 4 UniqueExchange5 and row 6 UniqueExchange7 share BG `Art/2DArt/UIImages/InGame/UniqueExchange/5/BG`. Row 5 (exchange 6) rid_76 = 1449; Words 1449 = "Thrillsteel" (if rid_76 points at Words; unverified).
- GraphicalItemExchangeSlot 10/11 (exchange 5): input inv 129, 2x3, condition 17 (Sceptre, Words 1609 Sacred Flame); output inv 130, **2x4**, no condition. Rows 16/17 (exchange 7): input inv 136 2x3 condition 31 (One Hand Sword, Words 643 Elysium); output inv 137 2x3, glow art of exchange 4.
- ItemConditions 18 `UniqueExchange5Output1` = class 15 Two Hand Sword + Words 759 Edge of Confluence (2x4 Arced Blade; fits the 2x4 output slot). Attached to no slot.
- ItemConditions 27-29 `FourTwoHandSwordUnique1-3` = Covetous Blade, Cursed Blade, Primordial Blade bases; also in 1.0.0c; used by no slot.
- QuestFlags: only `UniqueExchange2Used` (6377) and `UniqueExchange3Used` (6490) exist; no Exchange5/6/7 flag. `SacredFlameMonolithOpened` (2802) and `ReadSacredFlameMonolithGrlyph` (2803) are referenced by no .ot file.

### Burning Monolith / Arbiter of Ash (MapUberBoss_Monolith, level 74, "Flaming rite of the Fourth Edict")
- NPCTalk 1151 (Doryani, "Activation"): `SetInstanceLocalQuestFlag(EndGameSacredFlameDoryaniActivateMechanism); globals.precursor_computer ... activated`. NPCTalk 1152 ("The Way Opens"): sets league flag `EndgameBurningMonolithDoryaniComputerRoomSeen`, session flag `EndGameSacredFlameDoryaniMechanismTalk`, `RevealAtlasNode(MapUberBoss_Divinity, 4)`, opens the Atlas gate. Followed into .ot: summondoryani.ot (state activated = MechanismTalk), directtocomputertransition.ot (serialisation FinalPinnacleBossKilled -> ...ComputerRoomSeen), precursorcomputer.ot (states activated, map_complete). All of it is the Arbiter of Divinity progression; no item states, no NEVER_SET.
- Room objects (sacredflame_boss_01.arm): SacredFlameInteractionLocation (display "The Fourth Edict", server-toggled `interactable`, InteractionAction, minimap FlameSeed), SacredFlame orb, CorpseSheath (fake "HollowKnightBlade", disintegrates when the boss emerges), Throne, PrayerStatue x38, PrayingBlocker x3, MysteriousEntity (Kalguur Death horseman; Tecrod line "The power that once meant our doom... will now serve the Master!"), TransformMarker (empty server-only).
- Boss lines: PreEmerge "Mortal hands have contaminated Her virtue once more... By the Fourth Edict of the Mother Soul... her flesh shall be scorched anew."; Doryani after: "something... stole the Flame Seed as your battle drew to a close".
- Sacred Flame flavour (PoB): "Fire destroys, but fire also purifies. Life always springs anew."

### Elysium, Azmadi and the Sacred Reservoir
- Elysium flavour: "Like sands in the wind, time distorts beneath each strike. You will carve glory for the Faridun into the fabric of destiny." - Zarokh, the Temporal. Requiem flavour: "There is no true death for one such as myself... I will sever all that will be from all that has been." - Zarokh.
- NPCTextAudio 18592/19353 Azmadi glyph: "Zarokh, keeper of the ages, showed me the path through the Trial of the Sekhemas - and lent me the strength to walk it... And with Zarokh's gift, I will unite this land beneath my banner... for all time." - Azmadi, the Faridun Prince. Fight lines `Azmadi_EmpoweredByZarokh_A/B/C`.
- Azmadi (MonsterVarieties 2663 campaign, 2664 map, 3276 Conquerors boss) wields `FaridunBlackPrinceWeapon` / `OlrothSwordObject`. Map version is the boss of **MapCavernCity "Sacred Reservoir"** (area 340, level 65). Its boss room (terrain/maps/caverncity/rooms/unique/boss_01.arm) places CaptiveWaterDjinn, `WaterDjinnBayra` ("Grand Barya" pedestal, server-only, InteractionAction distance 400, Targetable only with flag `P2_7BossDefeatedJustNow`) and SummonAllyQimah. Conquerors version: area 513 Conquerors_FaridunQimah "Arid Reservoir". An endgame Conquerors variant .ot exists (faridunolrothconquerorsendgame.ot).
- Trial of the Sekhemas floor-4 boss room (sanctum/level_4/rooms/unique/boss_01.arm): Hourglass, ArenaCentreButton, Floor4_DecorativePortal, BalbalaReleasedDialogue/Merchant, SanctumWaterToKeyConverter, SanctumAscendancyDeviceFloor4. Zarokh .ot has death lines only; no item states. Balbala NPCTalk 478-492: no exchange.
- No NPCTalk script anywhere opens a GraphicalItemExchange (SendOpenScreen targets: Waypoint, CurrencyExchange, LoreweaveExchange, VerisiumSmithing, Instilling, ...). No .ot file opens a screen either.

### Requiem
- poe2db.tw/us/Requiem (2026-12-24): unique Requiem shows name and flavour only, no base type, no modifiers. Elysium page shows full mods and "1.0.0 New Unique item". Echo of Kalandra by contrast has mods listed (S-0505).

### Unique census (unique-census-1-0-1.tsv beside this file)
- Stash row but gold 0: Silver Wolves Heirloom (stash now hidden), Graveturn Bell, Guiding Palm (base form; its three "of the Heart/Mind/Eye" forms and Palm of the Dreamer have gold 42621).
- Gold changed 1.0.0c -> 1.0.1 only for Echo of Kalandra, Goldshaper, Zalatl's Ire, Gatecrasher (rows past Words 3100 shifted and are not real changes).
- Stash row and gold but not in PoB and 404 on poe2db: The Immortan, Husk of Dreams, Horns of Bynden, Aerisvane's Wings, Brynabas, Infernoclasp (stash hidden), Splinter of Loratta, The Dancing Mirage, Kingsguard (poe2db: only "Legacy of Kingsguard" Aldur's Legacy recipe). Present in 1.0.0c too.
- Hidden Items class 62: HiddenItem1x1..4x1 (+Ritual) MTX placeholders and `Four*Gamble` "Random <slot>" bases used by the Expedition Gambler and Ventor gamble strongbox. No secret use.
- Bloodvial of Sevira (CurrencyItems): "Applies a [Bloodmark] in place of a suffix modifier of your choice on an Amulet or Belt"; directions text says "amulet or ring".

### Side find (campaign)
- QuestFlags 6604-6606 KnightsSwordHeld/Used/AlchemyOrbPickedUp; quest item `KnightsSwordQuest` "Knight's Sword" ("It yearns to be returned to its rightful owner."); knightgravesword.ot "Return the Sword" in G1_7 Cemetery of the Eternals, titled place "Knight's Grave" with glyph; secret-room minimap icon flips on KnightsSwordUsed.

## Capture notes
Client text read directly; no in-game test. Column meaning of GraphicalItemExchange rid_76 is unverified. poe2db is community-maintained.
